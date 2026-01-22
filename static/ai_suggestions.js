async function fetchAISuggestions(){
  try{
    const res = await fetch('/ai_suggestions', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({})});
    const j = await res.json();
    if(!j.success) throw new Error(j.message||'AI error');
    return j.suggestions || [];
  }catch(err){ console.error('AI suggestion error', err); alert('AI suggestion failed: '+(err.message||err)); return []; }
}

function applySuggestionToPlan(text){
  if(!text) return;
  const title = document.getElementById('plan-title');
  const dt = document.getElementById('plan-datetime');
  if(title) title.value = text.trim();
}
function applySuggestionToTask(text){
  if(!text) return;
  const name = document.getElementById('task-name');
  const dt = document.getElementById('task-datetime');
  if(name) name.value = text.trim();
}
function applySuggestionToRoutine(text){
  if(!text) return;
  const name = document.getElementById('routine-name');
  const start = document.getElementById('routine-start');
  const end = document.getElementById('routine-end');
  // Very basic parsing: if suggestion contains "from HH:MM to HH:MM" extract times
  const lower = text.toLowerCase();
  const timeMatch = lower.match(/from\s+(\d{1,2}:?\d{0,2})\s*(to|-)\s*(\d{1,2}:?\d{0,2})/);
  if(name) name.value = text.split(/from|by|at/)[0].trim();
  if(timeMatch){
    if(start) start.value = timeMatch[1].includes(':')?timeMatch[1]:timeMatch[1]+':00';
    if(end) end.value = timeMatch[3].includes(':')?timeMatch[3]:timeMatch[3]+':00';
  }
}

// Attach to buttons if present
document.addEventListener('DOMContentLoaded', ()=>{
  const btnPlan = document.getElementById('ai-plan');
  if(btnPlan){ btnPlan.addEventListener('click', async ()=>{ btnPlan.disabled=true; const s = await fetchAISuggestions(); btnPlan.disabled=false; if(s.length) applySuggestionToPlan(s[0]); }); }

  const btnTask = document.getElementById('ai-task');
  if(btnTask){ btnTask.addEventListener('click', async ()=>{ btnTask.disabled=true; const s = await fetchAISuggestions(); btnTask.disabled=false; if(s.length) applySuggestionToTask(s[0]); }); }

  const btnRoutine = document.getElementById('ai-routine');
  if(btnRoutine){ btnRoutine.addEventListener('click', async ()=>{ btnRoutine.disabled=true; const s = await fetchAISuggestions(); btnRoutine.disabled=false; if(s.length) applySuggestionToRoutine(s[0]); }); }
});
