export function setupPlanPicker(filename?: string) {
  const openButton = document.querySelector<HTMLButtonElement>('#casino-open-plans')!;
  const dialog = document.querySelector<HTMLDialogElement>('#casino-plan-picker')!;
  const choices = document.querySelector<HTMLFieldSetElement>('#casino-plans')!;
  const guide = document.querySelector<HTMLDialogElement>('#guide')!;
  document.querySelector('#help')!.addEventListener('click', () => guide.showModal());
  guide.querySelector('.close')!.addEventListener('click', () => guide.close());
  const loadButton = document.querySelector<HTMLButtonElement>('#casino-load-plan')!;
  const planStatus = document.querySelector<HTMLElement>('#casino-plan-status')!;

  let refreshTimer: number | undefined;
  let lastFiles: string[] | undefined;
  let listing = false;

  function selectedPlan() {
    return choices.querySelector<HTMLInputElement>('input:checked')?.value;
  }

  function planOption(file: string, selected: boolean) {
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'radio';
    input.name = 'plan';
    input.required = true;
    input.value = file;
    input.checked = selected;
    const title = document.createElement('strong');
    title.textContent = file.replace(/\.json$/i, '');
    label.append(input, title);
    return label;
  }

  async function refreshPlans() {
    if (listing) return;
    listing = true;
    try {
      const response = await fetch('/api/planes', { cache: 'no-store' });
      if (!response.ok) throw new Error();
      const files: string[] = await response.json();
      if (!dialog.open) return;
      if (JSON.stringify(files) !== JSON.stringify(lastFiles)) {
        const current = selectedPlan() ?? filename;
        choices.replaceChildren(...files.map(file => planOption(file, file === current)));
        lastFiles = files;
      }
      choices.disabled = files.length === 0;
      loadButton.disabled = !selectedPlan();
      planStatus.textContent = '';
      if (!files.length) planStatus.textContent = 'Añade un JSON a la carpeta miniverse/planes.';
    } catch {
      choices.disabled = true;
      loadButton.disabled = true;
      planStatus.textContent = 'No se pudo consultar la carpeta de planes.';
    } finally {
      listing = false;
    }
  }

  openButton.addEventListener('click', () => {
    dialog.showModal();
    planStatus.textContent = 'Buscando planes…';
    void refreshPlans();
    refreshTimer = window.setInterval(refreshPlans, 1500);
  });
  dialog.addEventListener('close', () => window.clearInterval(refreshTimer));
  document.querySelector('#casino-close-plans')!.addEventListener('click', () => dialog.close());
  choices.addEventListener('change', () => { loadButton.disabled = !selectedPlan(); });

  return openButton;
}
