const log = document.getElementById('log');
const scanBtn = document.getElementById('scan');
if (scanBtn) {
  scanBtn.addEventListener('click', async () => {
    const p = document.getElementById('path').value;
    document.body.classList.add('scanning');
    log.textContent = 'Local demo: open a terminal and run\n' +
      `python backend/scr/core.py scan --debug --path ${p}`;
    setTimeout(()=>document.body.classList.remove('scanning'), 1200);
  });
}
