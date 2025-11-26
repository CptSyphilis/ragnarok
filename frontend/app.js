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

const contactForm = document.getElementById('contact-form');
if (contactForm) {
  contactForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const status = document.getElementById('contact-status');
    status.textContent = 'Thanks! We\'ll get back to you shortly.';
  });
}

const buyBtn = document.getElementById('buy-btn');
if (buyBtn) {
  buyBtn.addEventListener('click', () => {
    alert('Licensing portal coming soon. Contact us via the form below.');
  });
}
