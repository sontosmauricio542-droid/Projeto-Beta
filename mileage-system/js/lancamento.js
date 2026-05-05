// ============================================================
// LANCAMENTO.JS — Lógica do formulário de lançamento
// ============================================================

import { auth, db } from './firebase-config.js';
import {
  onAuthStateChanged,
  signOut
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  collection,
  addDoc,
  query,
  orderBy,
  limit,
  getDocs,
  serverTimestamp
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";

// ======================== AUTH GUARD ========================
onAuthStateChanged(auth, async (user) => {
  if (!user) {
    window.location.href = 'index.html';
    return;
  }
  initUserUI(user);
  await loadMiniTable();
});

// ======================== SIDEBAR MOBILE ========================
const sidebar   = document.getElementById('sidebar');
const overlay   = document.getElementById('sidebarOverlay');
const hamburger = document.getElementById('hamburger');

hamburger.addEventListener('click', () => {
  sidebar.classList.toggle('open');
  overlay.classList.toggle('visible');
});
overlay.addEventListener('click', () => {
  sidebar.classList.remove('open');
  overlay.classList.remove('visible');
});

// ======================== LOGOUT ========================
document.getElementById('btnLogout').addEventListener('click', async () => {
  await signOut(auth);
  window.location.href = 'index.html';
});

// ======================== USER UI ========================
function initUserUI(user) {
  const email   = user.email || '';
  document.getElementById('userAvatar').textContent = email.slice(0, 2).toUpperCase();
  document.getElementById('userName').textContent   = email;
  document.getElementById('userRole').textContent   = email.includes('admin') ? 'Administrador' : 'Operacional';
}

// ======================== INICIALIZAR DATA ========================
const inputData = document.getElementById('fData');
// Pré-preenche com hoje
inputData.value = new Date().toISOString().slice(0, 10);

// ======================== CÁLCULO AUTOMÁTICO ========================
const campos = ['fTacom', 'fGlobus', 'fOcioso', 'fImprodutivo'];

campos.forEach(id => {
  document.getElementById(id).addEventListener('input', calcular);
});

function calcular() {
  const tacom       = parseFloat(document.getElementById('fTacom').value)       || 0;
  const globus      = parseFloat(document.getElementById('fGlobus').value)      || 0;
  const ocioso      = parseFloat(document.getElementById('fOcioso').value)      || 0;
  const improdutivo = parseFloat(document.getElementById('fImprodutivo').value) || 0;

  const total     = tacom + globus;
  const diferenca = tacom - globus;
  const pctOcioso = total > 0 ? (ocioso / total) * 100 : 0;
  const eficiencia = total > 0
    ? Math.max(0, ((total - ocioso - improdutivo) / total) * 100)
    : 0;

  const elTotal    = document.getElementById('calcTotal');
  const elDif      = document.getElementById('calcDiferenca');
  const elPct      = document.getElementById('calcPctOcioso');
  const elEfic     = document.getElementById('calcEficiencia');

  elTotal.textContent    = fmtKm(total);
  elDif.textContent      = (diferenca >= 0 ? '+' : '') + fmtKm(diferenca);
  elPct.textContent      = pctOcioso.toFixed(1) + '%';
  elEfic.textContent     = eficiencia.toFixed(1) + '%';

  // Cores dinâmicas
  elDif.className  = 'calc-value ' + (diferenca < 0 ? 'red' : diferenca === 0 ? '' : 'green');
  elPct.className  = 'calc-value ' + (pctOcioso > 25 ? 'red' : pctOcioso > 15 ? '' : 'green');
  elEfic.className = 'calc-value ' + (eficiencia < 60 ? 'red' : eficiencia < 80 ? '' : 'green');

  // Alerta prévia
  atualizarAlertaForm(ocioso, diferenca, pctOcioso);
}

function atualizarAlertaForm(ocioso, diferenca, pctOcioso) {
  const alert = document.getElementById('formAlert');
  const title = document.getElementById('formAlertTitle');
  const msg   = document.getElementById('formAlertMsg');

  if (ocioso === 0 && diferenca === 0) {
    alert.style.display = 'none';
    return;
  }

  alert.style.display = 'flex';

  if (ocioso > 1000 || diferenca < 0) {
    alert.className = 'alert-banner alert-red';
    title.textContent = 'Indicadores Críticos Detectados';
    const partes = [];
    if (ocioso > 1000)   partes.push(`KM ocioso acima de 1.000 km (atual: ${fmtKm(ocioso)})`);
    if (diferenca < 0)   partes.push(`diferença negativa entre Tacom e Globus (${fmtKm(diferenca)})`);
    msg.textContent = partes.join(' e ') + '. Confirme os dados antes de salvar.';
  } else if (pctOcioso > 20 || ocioso > 700) {
    alert.className = 'alert-banner alert-yellow';
    title.textContent = 'Atenção: Ociosidade Elevada';
    msg.textContent = `O KM ocioso representa ${pctOcioso.toFixed(1)}% do total. Fique atento.`;
  } else {
    alert.style.display = 'none';
  }
}

// ======================== LIMPAR FORMULÁRIO ========================
document.getElementById('btnLimpar').addEventListener('click', () => {
  document.getElementById('formLancamento').reset();
  inputData.value = new Date().toISOString().slice(0, 10);
  document.getElementById('calcTotal').textContent     = '0 km';
  document.getElementById('calcDiferenca').textContent = '0 km';
  document.getElementById('calcPctOcioso').textContent = '0%';
  document.getElementById('calcEficiencia').textContent= '—';
  document.getElementById('formAlert').style.display   = 'none';
});

// ======================== SALVAR REGISTRO ========================
document.getElementById('formLancamento').addEventListener('submit', async (e) => {
  e.preventDefault();

  const data         = document.getElementById('fData').value;
  const turno        = document.getElementById('fTurno').value;
  const tacom        = parseFloat(document.getElementById('fTacom').value)       || 0;
  const globus       = parseFloat(document.getElementById('fGlobus').value)      || 0;
  const ocioso       = parseFloat(document.getElementById('fOcioso').value)      || 0;
  const improdutivo  = parseFloat(document.getElementById('fImprodutivo').value) || 0;
  const abastecimento= parseFloat(document.getElementById('fAbastecimento').value)|| 0;
  const obs          = document.getElementById('fObs').value.trim();

  // Validações básicas
  if (!data) {
    showToast('Informe a data do registro.', 'error');
    return;
  }
  if (tacom === 0 && globus === 0) {
    showToast('Informe ao menos Tacom ou Globus.', 'error');
    return;
  }

  const total     = tacom + globus;
  const diferenca = tacom - globus;

  const registro = {
    data,
    turno,
    tacom,
    globus,
    ocioso,
    improdutivo,
    abastecimento,
    total,
    diferenca,
    obs,
    timestamp: serverTimestamp(),
  };

  setSaving(true);

  try {
    await addDoc(collection(db, 'registros'), registro);
    showToast('Registro salvo com sucesso!', 'success');
    document.getElementById('btnLimpar').click();
    await loadMiniTable();
  } catch (err) {
    console.error('Erro ao salvar:', err);
    showToast('Erro ao salvar. Verifique a conexão.', 'error');
  } finally {
    setSaving(false);
  }
});

// ======================== MINI TABELA ========================
async function loadMiniTable() {
  const tbody = document.getElementById('miniTableBody');
  try {
    const q    = query(collection(db, 'registros'), orderBy('timestamp', 'desc'), limit(5));
    const snap = await getDocs(q);

    if (snap.empty) {
      tbody.innerHTML = '<tr><td colspan="6" class="table-empty">Nenhum registro ainda.</td></tr>';
      return;
    }

    tbody.innerHTML = snap.docs.map(d => {
      const r      = d.data();
      const dif    = Number(r.diferenca) || 0;
      const ocioso = Number(r.ocioso)    || 0;
      const status = ocioso > 1000 || dif < 0
        ? { cls:'red', txt:'Crítico' }
        : ocioso > 700
          ? { cls:'yellow', txt:'Atenção' }
          : { cls:'green', txt:'Normal' };

      return `
        <tr>
          <td><strong>${formatDataBR(r.data)}</strong></td>
          <td>${fmtKm(r.tacom)}</td>
          <td>${fmtKm(r.globus)}</td>
          <td>${fmtKm(r.ocioso)}</td>
          <td class="${dif < 0 ? 'text-red' : ''}" style="font-weight:600;">${dif >= 0 ? '+' : ''}${fmtKm(dif)}</td>
          <td><span class="badge badge-${status.cls}">${status.txt}</span></td>
        </tr>`;
    }).join('');
  } catch (err) {
    tbody.innerHTML = '<tr><td colspan="6" class="table-empty">Erro ao carregar.</td></tr>';
  }
}

// ======================== HELPERS ========================
function fmtKm(val, unit = 'km') {
  const n = Number(val) || 0;
  return n.toLocaleString('pt-BR', { maximumFractionDigits: 0 }) + ' ' + unit;
}

function formatDataBR(iso) {
  if (!iso) return '—';
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
}

function setSaving(on) {
  document.getElementById('btnSalvarText').classList.toggle('hidden', on);
  document.getElementById('btnSalvarSpinner').classList.toggle('hidden', !on);
  document.getElementById('btnSalvar').disabled = on;
  document.getElementById('loadingOverlay').classList.toggle('visible', on);
}

function showToast(msg, type = 'success') {
  const toast = document.getElementById('toast');
  const icon  = document.getElementById('toastIcon');
  document.getElementById('toastMsg').textContent = msg;
  icon.textContent = type === 'success' ? '✓' : '✕';
  toast.className = `toast ${type} visible`;
  setTimeout(() => toast.classList.remove('visible'), 3500);
}
