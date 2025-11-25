const log = document.getElementById('log')
const scanBtn = document.getElementById('scan')
scanBtn.addEventListener('click', async ()=>{
  log.textContent = 'Triggering backend scanner via CLI — use terminal: python3 backend/scr/core.py scan --debug --path ' + document.getElementById('path').value
})
