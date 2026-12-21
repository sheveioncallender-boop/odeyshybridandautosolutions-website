/** @odoo-module **/
function dateText(value) {
    if (!value) return 'The workshop will confirm your completion time.';
    const date = new Date(value.replace(' ', 'T') + 'Z');
    return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(undefined, {dateStyle:'medium', timeStyle:'short'}).format(date);
}
function init() {
    const root = document.querySelector('.ody-track[data-job-id]');
    if (!root || root.dataset.started) return;
    root.dataset.started = 'true';
    const id = root.dataset.jobId;
    root.querySelectorAll('[data-utc]').forEach(el => {el.textContent = dateText(el.dataset.utc);});
    let timer;
    let previous = '';
    const note = root.querySelector('#ody-refresh-note');
    async function refresh() {
        if (document.hidden) {timer = setTimeout(refresh, 20000); return;}
        try {
            const response = await fetch(`/my/garage/${id}/status`, {credentials:'same-origin', cache:'no-store', headers:{Accept:'application/json'}});
            if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) throw new Error('Unavailable');
            const data = await response.json();
            root.querySelector('#ody-current-status').textContent = data.state;
            root.querySelector('#ody-expected').textContent = dateText(data.expected);
            const signature = JSON.stringify(data.updates);
            if (signature !== previous) {
                const list = root.querySelector('#ody-updates');
                const entries = data.updates.map(update => {
                    const article = document.createElement('article'); article.className = 'ody-update';
                    const time = document.createElement('time'); time.textContent = dateText(update.date);
                    const title = document.createElement('h3'); title.textContent = update.title;
                    const body = document.createElement('p'); body.textContent = update.body;
                    article.append(time, title, body);
                    if (update.photo) {const img=document.createElement('img');img.src=`/my/garage/${id}/photo/${update.id}`;img.alt='Workshop progress photo';img.loading='lazy';article.append(img);}
                    return article;
                });
                if (!entries.length) {const p=document.createElement('p');p.textContent='The workshop will post your first update here.';entries.push(p);}
                list.replaceChildren(...entries); previous=signature;
            }
            note.textContent = `Last checked ${new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})} · refreshes every 20 seconds`;
        } catch (_) {note.textContent='Updates paused. Check your connection or sign in again; the last displayed update is retained.';}
        timer=setTimeout(refresh,20000);
    }
    timer=setTimeout(refresh,20000);
    window.addEventListener('pagehide',()=>clearTimeout(timer),{once:true});
}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',init,{once:true}); else init();
