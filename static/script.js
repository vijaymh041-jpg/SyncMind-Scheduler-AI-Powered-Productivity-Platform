// Shared script for Routine Hub UI
(function(){
  function toggleAddSection(sectionId){
    var section = document.getElementById(sectionId);
    if(!section) return;
    section.style.display = (section.style.display === 'block') ? 'none' : 'block';
  }

  function renderPagination(containerId, page, per_page, total, onClick){
    const container = document.getElementById(containerId);
    if(!container) return;
    container.innerHTML='';
    const totalPages = Math.max(1, Math.ceil(total / per_page));
    if(totalPages<=1) return;
    for(let p=1;p<=totalPages;p++){
      const btn = document.createElement('button'); btn.className='btn small'; btn.textContent=p; if(p===page) btn.disabled=true;
      btn.addEventListener('click', ()=>onClick(p, per_page));
      container.appendChild(btn);
    }
  }

  async function fetchJSON(url, opts){
    const res = await fetch(url, opts||{});
    return res.json();
  }

  // Delegated handler for view/edit/delete for tasks/routines/plans using data-action attributes
  document.addEventListener('click', async function(e){
    var t = e.target;
    if(!t) return;
    // View task/routine/plan
    if(t.matches('.view-task, .view-routine, .view-plan')){
      var id = t.getAttribute('data-id');
      if(!id) return;
      var type = t.matches('.view-task')? 'task' : t.matches('.view-routine')? 'routine' : 'plan';
      try{
        const j = await fetchJSON(`/api/${type}/${id}`);
        if(j && (j.task||j.routine||j.plan)){
          const obj = j.task||j.routine||j.plan;
          alert(Object.keys(obj).map(k=>`${k}: ${obj[k]}`).slice(0,8).join('\n'));
        } else alert('Unable to load ' + type);
      }catch(err){console.error(err);}
    }

    // Delete
    if(t.matches('.del-task, .del-routine, .del-plan')){
      if(!confirm('Delete this item?')) return;
      var id = t.getAttribute('data-id');
      if(!id) return;
      var type = t.matches('.del-task')? 'task' : t.matches('.del-routine')? 'routine' : 'plan';
      try{
        const j = await fetchJSON(`/delete_${type}/${id}`, {method:'DELETE'});
        if(j && j.success) location.reload(); else alert(j.message||'Error');
      }catch(err){console.error(err);}
    }

    // Edit handled in-page by existing inline handlers; keep this lightweight.
  });

  // Init FullCalendar on plan page if present
  document.addEventListener('DOMContentLoaded', function(){
    // Apply saved theme (light/dark)
    try{
      var saved = localStorage.getItem('theme');
      if(saved === 'light') document.body.classList.add('light-mode');
      else if(saved === 'dark') document.body.classList.remove('light-mode');
    }catch(e){ }

    // Theme toggle button (if present anywhere)
    var tbtn = document.getElementById('theme-toggle');
    if(tbtn){ tbtn.addEventListener('click', function(){ document.body.classList.toggle('light-mode'); localStorage.setItem('theme', document.body.classList.contains('light-mode') ? 'light' : 'dark'); }); }

    var calEl = document.getElementById('plan-calendar');
    if(calEl && window.FullCalendar){
      var calendar = new FullCalendar.Calendar(calEl, {
        initialView: 'dayGridMonth',
        headerToolbar: { left: 'prev,next today', center: 'title', right: 'dayGridMonth,timeGridWeek,timeGridDay' },
        dateClick: function(info){
          var title = prompt('Add reminder title for ' + info.dateStr);
          if(!title) return;
          var payload = { title: title, date: info.dateStr, time: '' };
          fetch('/add_plan', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)})
            .then(r=>r.json()).then(j=>{ if(j.success){ alert(j.message||'Added'); location.reload(); } else alert(j.message||'Error'); })
            .catch(e=>console.error(e));
        },
        events: function(fetchInfo, successCallback, failureCallback){
          fetch('/api/my_plans')
            .then(r=>r.json()).then(data=>{
              const evts = (data.plans||[]).map(p=>({id:p._id, title:p.title, start:p.date + (p.time?('T'+p.time):'' )}));
              successCallback(evts);
            }).catch(err=>failureCallback(err));
        }
      });
      calendar.render();
    }
  });

  // Expose utility functions globally used by templates
  window.toggleAddSection = toggleAddSection;
  window.renderPagination = renderPagination;
  window.fetchJSON = fetchJSON;
})();
