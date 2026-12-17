// --- Тема ---
(function initTheme() {
    const saved = localStorage.getItem("notes_theme") || "light";
    document.documentElement.setAttribute("data-theme", saved);
    document.addEventListener("DOMContentLoaded", () => {
        const sel = document.getElementById("themeSelect");
        if (!sel) return;
        sel.value = saved;
        sel.addEventListener("change", () => {
            document.documentElement.setAttribute("data-theme", sel.value);
            localStorage.setItem("notes_theme", sel.value);
        });
    });
})();

// --- Лайтбокс ---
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

// --- Файлы, превью, Ctrl+V и черновик новой заметки ---
document.addEventListener("DOMContentLoaded", () => {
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
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });
    }

    function base64ToFile(dataUrl, name, type) {
        const arr = dataUrl.split(",");
        const mimeMatch = arr[0].match(/:(.*?);/);
        const mime = mimeMatch ? mimeMatch[1] : (type || "application/octet-stream");
        const bstr = atob(arr[1]);
        let n = bstr.length;
        const u8arr = new Uint8Array(n);
        while (n--) {
            u8arr[n] = bstr.charCodeAt(n);
        }
        return new File([u8arr], name || "file", { type: mime });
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
                    const dataUrl = await fileToBase64(f);
                    draft.files.push({
                        name: f.name,
                        type: f.type,
                        dataUrl: dataUrl
                    });
                } catch (e) {
                    console.warn("Не удалось сохранить файл в черновик:", e);
                }
            }
        }

        try {
            sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
        } catch (e) {
            try {
                draft.files = [];
                sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
            } catch (e2) {
                console.warn("Черновик не поместился в хранилище браузера");
            }
        }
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
            const draft = JSON.parse(raw);
            const titleEl = form.querySelector('[name="title"]');
            const bodyEl = form.querySelector('[name="body"]');
            const tagsEl = form.querySelector('[name="tags"]');
            const dtEl = form.querySelector('[name="created_at"]');

            if (titleEl && !titleEl.value) titleEl.value = draft.title || "";
            if (bodyEl && !bodyEl.value) bodyEl.value = draft.body || "";
            if (tagsEl && !tagsEl.value) tagsEl.value = draft.tags || "";
            if (dtEl && !dtEl.value) dtEl.value = draft.created_at || "";

            if (Array.isArray(draft.files) && draft.files.length) {
                const restored = [];
                for (const item of draft.files) {
                    try {
                        restored.push(base64ToFile(item.dataUrl, item.name, item.type));
                    } catch (e) {
                        console.warn("Не удалось восстановить файл из черновика", e);
                    }
                }
                if (restored.length) {
                    collectedFiles = restored;
                    syncInput(false);
                }
            }

            if (draft.title || draft.body || draft.tags || (draft.files && draft.files.length)) {
                showDraftNotice();
            }
        } catch (e) {
            console.warn("Ошибка восстановления черновика:", e);
        }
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
            btn.title = "Убрать файл";
            btn.onclick = () => {
                collectedFiles.splice(idx, 1);
                syncInput();
            };
            div.appendChild(btn);

            if (file.type.startsWith("image/")) {
                const img = document.createElement("img");
                img.src = URL.createObjectURL(file);
                div.appendChild(img);
            } else {
                const icon = document.createElement("span");
                icon.textContent = "📄";
                icon.style.fontSize = "28px";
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
        const pastedFiles = [];
        for (let i = 0; i < items.length; i++) {
            if (items[i].kind === "file") {
                const f = items[i].getAsFile();
                if (f) pastedFiles.push(f);
            }
        }
        if (pastedFiles.length > 0) {
            e.preventDefault();
            collectedFiles = collectedFiles.concat(pastedFiles);
            syncInput();
        }
    });

    if (form) {
        form.addEventListener("input", () => {
            saveDraft();
        });
        form.addEventListener("submit", () => {
            isSubmitting = true;
            sessionStorage.removeItem(DRAFT_KEY);
        });
    }

    renderPreviews();
    loadDraft();
});