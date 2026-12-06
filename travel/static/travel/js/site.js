const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
const revealItems = document.querySelectorAll('.reveal');

if (!motionPreference.matches && 'IntersectionObserver' in window) {
  const observer = new IntersectionObserver((entries) => {
    for (const { target, isIntersecting } of entries) {
      if (isIntersecting) {
        target.classList.remove('awaiting-reveal');
        observer.unobserve(target);
      }
    }
  }, { rootMargin: '0px 0px -6% 0px' });

  for (const item of revealItems) {
    if (item.getBoundingClientRect().top >= window.innerHeight) {
      item.classList.add('awaiting-reveal');
      observer.observe(item);
    }
  }

  motionPreference.addEventListener('change', ({ matches }) => {
    if (matches) {
      observer.disconnect();
      for (const item of revealItems) item.classList.remove('awaiting-reveal');
    }
  });
}

const planner = document.getElementById('planner');
const submit = document.getElementById('go');
const loading = document.getElementById('loading');

if (planner && submit && loading) {
  planner.addEventListener('submit', () => {
    submit.disabled = true;
    loading.hidden = false;
  });
  window.addEventListener('pageshow', () => {
    submit.disabled = false;
    loading.hidden = true;
  });
}
