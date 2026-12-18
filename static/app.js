// Темы и расположение
(function initPrefs() {
    const savedTheme = localStorage.getItem("notes_theme") || "light";
    const savedLayout = localStorage.getItem("notes_layout") || "grid";
    document.documentElement.setAttribute("data-theme", savedTheme);
    document.body.setAttribute("data-layout", savedLayout);

    document.addEventListener("DOMContentLoaded", () => {
        const tSel = document.getElementById("themeSelect");
        const lSel = document.getElementById("layoutSelect");
        if (tSel) {
            tSel.value = savedTheme;
            tSel.addEventListener("change", () => {
                document.documentElement.setAttribute("data-theme", tSel.value);
                localStorage.setItem("notes_theme", tSel.value);
            });
        }
        if (lSel) {
            lSel.value = savedLayout;
            lSel.addEventListener("change", () => {
                document.body.setAttribute("data-layout", lSel.value);
                localStorage.setItem("notes_layout", lSel.value);
            });
        }
    });
})();

function openLightbox(src) {
    const box = document.getElementById("lightbox");
    const img = document.getElementById("lightbox-img");
    if (!box || !img) return;
    img.src = src;
    box.classList.add("active");
}
function closeLightbox() {
    const box = document.getElementById("lightbox");
    if (box) box.classList.remove("active");
}
document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLightbox();
});

document.addEventListener("DOMContentLoaded", () => {
    // Вставка стикеров в текст
    const noteBody = document.getElementById("noteBody");
    document.querySelectorAll(".sticker-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            const val = btn.dataset.sticker || "";
            if (!noteBody) return;
            const start = noteBody.selectionStart || noteBody.value.length;
            const end = noteBody.selectionEnd || noteBody.value.length;
            noteBody.value = noteBody.value.slice(0, start) + val + noteBody.value.slice(end);
            noteBody.focus();
            noteBody.selectionStart = noteBody.selectionEnd = start + val.length;
            noteBody.dispatchEvent(new Event("input"));
        });
    });

    const fileInput = document.getElementById("fileInput");
    const previewArea = document.getElementById("previewArea");
    const form = document.getElementById("noteForm");
    if (!fileInput || !previewArea) return;

    let collectedFiles = Array.from(fileInput.files || []);
    const DRAFT_KEY = "notes_draft_v1";
    const FILE_LIMIT = 2 * 1024 * 1024;
    let isSubmitting = false;

    function fileToBase64(file) {
        return new Promise((resolve, reject) => {
            const r = new FileReader();
            r.onload = () => resolve(r.result);
            r.onerror = reject;
            r.readAsDataURL(file);
        });
    }
    function base64ToFile(dataUrl, name, type) {
        const arr = dataUrl.split(",");
        const mimeMatch = arr[0].match(/:(.*?);/);
        const mime = mimeMatch ? mimeMatch[1] : (type || "application/octet-stream");
        const bstr = atob(arr[1]);
        const u8 = new Uint8Array(bstr.length);
        for (let i = 0; i < bstr.length; i++) u8[i] = bstr.charCodeAt(i);
        return new File([u8], name || "file", { type: mime });
    }

    async function saveDraft() {
        if (!form || isSubmitting) return;
        const draft = {
            title: form.querySelector('[name="title"]')?.value || "",
            body: form.querySelector('[name="body"]')?.value || "",
            tags: form.querySelector('[name="tags"]')?.value || "",
            created_at: form.querySelector('[name="created_at"]')?.value || "",
            files: []
        };
        for (const f of collectedFiles) {
            if (f.size <= FILE_LIMIT) {
                try {
                    draft.files.push({ name: f.name, type: f.type, dataUrl: await fileToBase64(f) });
                } catch (e) {}
            }
        }
        try { sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft)); }
        catch (e) { draft.files = []; try { sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft)); } catch (e2) {} }
    }

    function showDraftNotice() {
        if (!form || document.getElementById("draftNotice")) return;
        const notice = document.createElement("div");
        notice.id = "draftNotice";
        notice.className = "flash";
        notice.style.display = "flex";
        notice.style.justifyContent = "space-between";
        notice.style.alignItems = "center";
        notice.style.gap = "10px";
        const text = document.createElement("span");
        text.textContent = "📝 Черновик заметки восстановлен.";
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-ghost btn-sm";
        btn.textContent = "Очистить черновик";
        btn.onclick = () => {
            sessionStorage.removeItem(DRAFT_KEY);
            form.reset();
            collectedFiles = [];
            syncInput(false);
            notice.remove();
        };
        notice.appendChild(text);
        notice.appendChild(btn);
        form.parentElement.insertBefore(notice, form);
    }

    async function loadDraft() {
        if (!form) return;
        const raw = sessionStorage.getItem(DRAFT_KEY);
        if (!raw) return;
        try {
            const d = JSON.parse(raw);
            const t = form.querySelector('[name="title"]');
            const b = form.querySelector('[name="body"]');
            const tg = form.querySelector('[name="tags"]');
            const dt = form.querySelector('[name="created_at"]');
            if (t && !t.value) t.value = d.title || "";
            if (b && !b.value) b.value = d.body || "";
            if (tg && !tg.value) tg.value = d.tags || "";
            if (dt && !dt.value) dt.value = d.created_at || "";
            if (Array.isArray(d.files) && d.files.length) {
                collectedFiles = d.files.map((item) => {
                    try { return base64ToFile(item.dataUrl, item.name, item.type); }
                    catch (e) { return null; }
                }).filter(Boolean);
                syncInput(false);
            }
            if (d.title || d.body || d.tags || (d.files && d.files.length)) showDraftNotice();
        } catch (e) {}
    }

    function syncInput(shouldSave = true) {
        const dt = new DataTransfer();
        collectedFiles.forEach((f) => dt.items.add(f));
        fileInput.files = dt.files;
        renderPreviews();
        if (shouldSave) saveDraft();
    }

    function renderPreviews() {
        previewArea.innerHTML = "";
        collectedFiles.forEach((file, idx) => {
            const div = document.createElement("div");
            div.className = "preview-item";
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "preview-remove";
            btn.textContent = "×";
            btn.onclick = () => { collectedFiles.splice(idx, 1); syncInput(); };
            div.appendChild(btn);
            if (file.type.startsWith("image/")) {
                const img = document.createElement("img");
                img.src = URL.createObjectURL(file);
                div.appendChild(img);
            } else {
                const icon = document.createElement("span");
                icon.textContent = "📄";
                div.appendChild(icon);
            }
            const name = document.createElement("span");
            name.textContent = file.name || "вставленное_изображение.png";
            div.appendChild(name);
            previewArea.appendChild(div);
        });
    }

    fileInput.addEventListener("change", () => {
        collectedFiles = Array.from(fileInput.files || []);
        renderPreviews();
        saveDraft();
    });

    document.addEventListener("paste", (e) => {
        const items = (e.clipboardData || window.clipboardData)?.items;
        if (!items) return;
        const pasted = [];
        for (let i = 0; i < items.length; i++) {
            if (items[i].kind === "file") {
                const f = items[i].getAsFile();
                if (f) pasted.push(f);
            }
        }
        if (pasted.length) {
            e.preventDefault();
            collectedFiles = collectedFiles.concat(pasted);
            syncInput();
        }
    });

    if (form) {
        form.addEventListener("input", saveDraft);
        form.addEventListener("submit", (e) => {
            const title = form.querySelector('[name="title"]')?.value.trim();
            const body = form.querySelector('[name="body"]')?.value.trim();
            if (!title || !body) {
                e.preventDefault();
                alert("Заполните заголовок и текст заметки.");
                return;
            }
            isSubmitting = true;
            sessionStorage.removeItem(DRAFT_KEY);
        });
    }

    renderPreviews();
    loadDraft();
});