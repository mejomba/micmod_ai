/* One modal; each action button carries its own scoped URL. */
function initPackingComments(translate, csrfToken, language) {
    const modal = document.getElementById('pk-comment-modal');
    if (!modal) return;
    const instance = bootstrap.Modal.getOrCreateInstance(modal);
    const heading = modal.querySelector('.modal-title');
    const status = modal.querySelector('[data-comment-status]');
    const history = modal.querySelector('[data-comment-history]');
    const form = modal.querySelector('[data-comment-form]');
    const text = form.querySelector('textarea');
    const submit = form.querySelector('button[type="submit"]');
    const picker = form.querySelector('input[type="file"]');
    const selected = form.querySelector('[data-selected-files]');
    const hint = form.querySelector('#pk-attachment-limits');
    const close = modal.querySelector('[data-comment-close]');
    close.addEventListener('click', () => instance.hide());
    const icons = {
        pdf: 'pdf', xlsx: 'excel', csv: 'csv', docx: 'word',
        jpg: 'image', jpeg: 'image', png: 'image', txt: 'alt',
    };
    const mib = 1024 * 1024;
    let files = [];
    let limits;
    let active = null;

    function announce(key, error = false) {
        status.textContent = key ? translate(key) : '';
        status.classList.toggle('text-danger', error);
    }

    function updateCounts(url, count) {
        document.querySelectorAll('[data-comment-url]').forEach(button => {
            if (button.dataset.commentUrl === url) {
                button.querySelector('[data-comment-count]').textContent = count;
            }
        });
    }

    function fileDetails(file, element) {
        element.className = 'pk-comment-file';
        const icon = document.createElement('i');
        const type = icons[file.name.split('.').pop().toLowerCase()];
        icon.className = 'fas fa-file' + (type ? '-' + type : '');
        icon.setAttribute('aria-hidden', 'true');
        const name = document.createElement('bdi');
        name.textContent = file.name;
        element.append(icon, name);
        if (file.size != null) {
            const size = document.createElement('small');
            size.dir = 'ltr';
            size.textContent = file.size < 1024 ? file.size + ' B'
                : file.size < mib ? (file.size / 1024).toFixed(1) + ' KiB'
                : (file.size / mib).toFixed(2) + ' MiB';
            element.append(size);
        }
    }

    function renderSelection() {
        selected.replaceChildren();
        files.forEach((file, index) => {
            const row = document.createElement('li');
            fileDetails(file, row);
            const remove = document.createElement('button');
            remove.type = 'button';
            remove.className = 'btn btn-sm btn-light-danger';
            remove.textContent = '×';
            remove.title = translate('pk_attachment_remove');
            remove.setAttribute('aria-label', remove.title + ' ' + file.name);
            remove.addEventListener('click', () => {
                files.splice(index, 1);
                renderSelection();
                announce('');
                (selected.querySelectorAll('button')[index] || picker).focus();
            });
            row.append(remove);
            selected.append(row);
        });
    }

    function resetForm() {
        form.reset();
        files = [];
        renderSelection();
    }

    function setBusy(busy) {
        submit.disabled = picker.disabled = close.disabled = text.readOnly = busy;
        form.setAttribute('aria-busy', String(busy));
        selected.querySelectorAll('button').forEach(button => { button.disabled = busy; });
    }

    modal.addEventListener('hide.bs.modal', event => {
        if (submit.disabled) event.preventDefault();
    });

    picker.addEventListener('change', () => {
        const added = Array.from(picker.files);
        picker.value = '';
        const next = files.concat(added);
        if (next.length > limits.count) return announce('pk_attachment_count', true);
        if (added.some(file => !file.size || file.size > limits.each)) return announce('pk_attachment_size', true);
        if (next.reduce((sum, file) => sum + file.size, 0) > limits.total) {
            return announce('pk_attachment_total', true);
        }
        files = next;
        renderSelection();
        announce('');
    });

    function show(body, saved = false) {
        limits = body.limits;
        picker.accept = limits.accept;
        hint.textContent = translate('pk_attachment_limits')
            .replace('{count}', limits.count).replace('{each}', limits.each / mib)
            .replace('{total}', limits.total / mib).replace('{name}', limits.name);
        history.replaceChildren();
        for (const comment of body.comments) {
            const row = document.createElement('article');
            row.className = 'border rounded p-2';
            const details = document.createElement('div');
            details.className = 'd-flex flex-wrap gap-2 align-items-baseline text-muted small';
            const author = document.createElement('strong');
            author.textContent = comment.author || translate('pk_comment_unknown_author');
            const date = document.createElement('time');
            date.dateTime = comment.datetime;
            date.textContent = comment.date;
            details.append(author, date);
            if (comment.legacy) {
                const legacy = document.createElement('span');
                legacy.textContent = translate('pk_comment_legacy');
                details.append(legacy);
            }
            const content = document.createElement('div');
            content.className = 'pk-comment-text';
            content.dir = 'auto';
            content.textContent = comment.text;
            row.append(details, content);
            for (const file of comment.attachments || []) {
                const link = document.createElement('a');
                link.href = file.url;
                link.download = file.name;
                link.setAttribute('aria-label', translate('pk_attachment_download') + ' ' + file.name);
                fileDetails(file, link);
                row.append(link);
            }
            history.append(row);
        }
        form.hidden = !body.can_post;
        announce(saved ? 'pk_comment_saved' : body.count ? '' : 'pk_comment_empty');
    }

    async function request(target, options) {
        const url = new URL(target.url, location.origin);
        url.searchParams.set('lang', language());
        const response = await fetch(url, {
            ...options,
            credentials: 'same-origin',
            headers: {Accept: 'application/json', ...options?.headers},
        });
        const body = await response.json();
        if (!response.ok) throw new Error(body.error || 'pk_comment_error');
        updateCounts(target.url, body.count);
        return body;
    }

    document.addEventListener('click', async event => {
        const button = event.target.closest('[data-comment-url]');
        if (!button || submit.disabled) return;
        const target = {url: button.dataset.commentUrl, button};
        active = target;
        modal.dir = language() === 'fa' ? 'rtl' : 'ltr';
        heading.textContent = translate(button.dataset.commentTitleKey) + ' · ' + button.dataset.commentLabel;
        instance.show(button);
        history.replaceChildren();
        resetForm();
        form.hidden = true;
        setBusy(false);
        announce('pk_comment_loading');
        try {
            const body = await request(target);
            if (active === target) show(body);
        } catch (_) {
            if (active === target) announce('pk_comment_error', true);
        }
    });

    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (!active || submit.disabled) return;
        if (!text.value.trim()) {
            announce('pk_comment_invalid', true);
            text.focus();
            return;
        }
        const target = active;
        setBusy(true);
        announce(files.length ? 'pk_attachment_uploading' : 'pk_comment_loading');
        try {
            const headers = {'X-CSRFToken': csrfToken()};
            let payload;
            if (files.length) {
                payload = new FormData();
                payload.append('text', text.value);
                files.forEach(file => payload.append('attachments', file));
            } else {
                headers['Content-Type'] = 'application/json';
                payload = JSON.stringify({text: text.value});
            }
            const body = await request(target, {
                method: 'POST',
                headers,
                body: payload,
            });
            if (active === target) {
                resetForm();
                show(body, true);
            }
        } catch (error) {
            if (active === target) announce(
                /^pk_(?:attachment_[a-z]+|comment_(?:invalid|forbidden|error))$/.test(error.message)
                    ? error.message : files.length ? 'pk_attachment_failed' : 'pk_comment_error', true);
        } finally {
            if (active === target) setBusy(false);
        }
    });

    modal.addEventListener('hidden.bs.modal', () => {
        active?.button.focus();
        active = null;
        resetForm();
    });
    modal.dataset.commentReady = 'true';
}
