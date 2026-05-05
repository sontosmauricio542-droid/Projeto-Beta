// ============================================================
// DASHBOARD.JS — Lógica principal do dashboard
// ============================================================

import { auth, db } from './firebase-config.js';
import {
  onAuthStateChanged,
  signOut
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";
import {
  collection,
  query,
  orderBy,
  limit,
  getDocs,
  where,
  Timestamp
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-firestore.js";

// ======================== AUTH GUARD ========================
onAuthStateChanged(auth, async (user) => {
  if (!user) {
    window.location.href = 'index.html';
    return;
  }
  initUserUI(user);
  await loadDashboard();
});

// ======================== SIDEBAR MOBILE ========================
const sidebar        = document.getElementById('sidebar');
const overlay        = document.getElementById('sidebarOverlay');
const hamburger      = document.getElementById('hamburger');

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

// ======================== FILTROS DE DATA ========================
const filterDate      = document.getElementById('filterDate');
const filterDateTable = document.getElementById('filterDateTable');
const btnClear        = document.getElementById('btnClearFilter');

filterDate.addEventListener('change', () => {
  filterDateTable.value = filterDate.value;
  loadDashboard(filterDate.value || null);
});
filterDateTable.addEventListener('change', () => {
  filterDate.value = filterDateTable.value;
  loadDashboard(filterDateTable.value || null);
});
btnClear.addEventListener('click', () => {
  filterDate.value = '';
  filterDateTable.value = '';
  loadDashboard(null);
});

// ======================== USER UI ========================
function initUserUI(user) {
  const email  = user.email || '';
  const initials = email.slice(0, 2).toUpperCase();
  document.getElementById('userAvatar').textContent = initials;
  document.getElementById('userName').textContent   = email;

  // Define função pelo e-mail (simplificado; ajuste conforme suas regras de negócio)
  const role = email.includes('admin') ? 'Administrador' : 'Operacional';
  document.getElementById('userRole').textContent = role;

  // Data atual no topbar
  const hoje = new Date();
  document.getElementById('topbarDate').textContent =
    hoje.toLocaleDateString('pt-BR', { weekday:'long', year:'numeric', month:'long', day:'numeric' });
}

// ======================== LOAD DASHBOARD ========================
async function loadDashboard(filterIso = null) {
  showLoading(true);

  try {
    // Busca todos os registros (últimos 90 registros)
    const col   = collection(db, 'registros');
    const q     = query(col, orderBy('timestamp', 'desc'), limit(90));
    const snap  = await getDocs(q);
    const todos = snap.docs.map(d => ({ id: d.id, ...d.data() }));

    // Calcula os KPIs do dia (filtrado ou hoje)
    const diaAlvo = filterIso || getTodayIso();
    const dodia   = todos.filter(r => r.data === diaAlvo);
    const kpiData = somaRegistros(dodia);

    atualizarCards(kpiData, dodia.length);
    atualizarAlerta(kpiData, dodia.length);

    // Gráficos: últimos 7 dias
    const ultimos7 = getUltimos7Dias();
    const dadosGrafico = ultimos7.map(dia => {
      const regs = todos.filter(r => r.data === dia);
      return { dia, ...somaRegistros(regs) };
    });

    renderChartLinha(dadosGrafico);
    renderChartBarras(dadosGrafico);

    // Tabela: aplica filtro por data se houver
    const paraTabela = filterIso
      ? todos.filter(r => r.data === filterIso)
      : todos.slice(0, 30);

    renderTabela(paraTabela, filterIso);

  } catch (err) {
    console.error('Erro ao carregar dashboard:', err);
    showToast('Erro ao carregar dados. Verifique a conexão.', 'error');
  } finally {
    showLoading(false);
  }
}

// ======================== SOMA REGISTROS ========================
function somaRegistros(registros) {
  return registros.reduce((acc, r) => ({
    tacom:         acc.tacom         + (Number(r.tacom)         || 0),
    globus:        acc.globus        + (Number(r.globus)        || 0),
    ocioso:        acc.ocioso        + (Number(r.ocioso)        || 0),
    improdutivo:   acc.improdutivo   + (Number(r.improdutivo)   || 0),
    abastecimento: acc.abastecimento + (Number(r.abastecimento) || 0),
    total:         acc.total         + (Number(r.total)         || 0),
    diferenca:     acc.diferenca     + (Number(r.diferenca)     || 0),
  }), { tacom:0, globus:0, ocioso:0, improdutivo:0, abastecimento:0, total:0, diferenca:0 });
}

// ======================== ATUALIZAR CARDS ========================
function atualizarCards(kpi, qtd) {
  const fmt = (n) => n.toLocaleString('pt-BR', { maximumFractionDigits: 0 });

  // KM Total
  document.getElementById('cardKmTotal').textContent = fmt(kpi.total) + ' km';

  // KM Ocioso — alerta se > 1000
  const cardOcioso = document.getElementById('cardKmOcioso');
  const badgeOcioso = document.getElementById('badgeKmOcioso');
  const accentOcioso = document.getElementById('accentOcioso');
  cardOcioso.textContent = fmt(kpi.ocioso) + ' km';

  if (kpi.ocioso > 1000) {
    cardOcioso.className = 'kpi-value text-red';
    badgeOcioso.className = 'kpi-badge critical';
    badgeOcioso.textContent = '⚠ Crítico';
    accentOcioso.style.background = 'var(--red)';
  } else if (kpi.ocioso > 700) {
    cardOcioso.className = 'kpi-value text-yellow';
    badgeOcioso.className = 'kpi-badge warn';
    badgeOcioso.textContent = '↑ Atenção';
    accentOcioso.style.background = 'var(--yellow)';
  } else {
    cardOcioso.className = 'kpi-value text-green';
    badgeOcioso.className = 'kpi-badge ok';
    badgeOcioso.textContent = '✓ Normal';
    accentOcioso.style.background = 'var(--green)';
  }

  // Abastecimento
  const badgeAbast = document.getElementById('badgeAbastecimento');
  document.getElementById('cardAbastecimento').textContent = fmt(kpi.abastecimento) + ' L';
  badgeAbast.textContent = qtd + ' registro' + (qtd !== 1 ? 's' : '');

  // Diferença
  const cardDif    = document.getElementById('cardDiferenca');
  const badgeDif   = document.getElementById('badgeDiferenca');
  const accentDif  = document.getElementById('accentDiferenca');
  const iconDif    = document.getElementById('iconDiferenca');
  cardDif.textContent = (kpi.diferenca >= 0 ? '+' : '') + fmt(kpi.diferenca) + ' km';

  if (kpi.diferenca < 0) {
    cardDif.className = 'kpi-value text-red';
    badgeDif.className = 'kpi-badge critical';
    badgeDif.textContent = '↓ Negativa';
    accentDif.style.background = 'var(--red)';
    iconDif.style.background   = 'var(--red-bg)';
    iconDif.style.color        = 'var(--red)';
  } else if (kpi.diferenca === 0) {
    cardDif.className = 'kpi-value text-green';
    badgeDif.className = 'kpi-badge ok';
    badgeDif.textContent = '= Zerada';
    accentDif.style.background = 'var(--green)';
  } else {
    cardDif.className = 'kpi-value';
    badgeDif.className = 'kpi-badge ok';
    badgeDif.textContent = '↑ Positiva';
  }

  // Badge KM Total
  const badgeTotal = document.getElementById('badgeKmTotal');
  badgeTotal.className = 'kpi-badge ok';
  badgeTotal.textContent = 'T: ' + fmt(kpi.tacom) + ' | G: ' + fmt(kpi.globus);
}

// ======================== ALERTA / RESUMO DO DIA ========================
function atualizarAlerta(kpi, qtd) {
  const banner = document.getElementById('alertBanner');
  const title  = document.getElementById('alertTitle');
  const msg    = document.getElementById('alertMsg');

  if (qtd === 0) {
    banner.className = 'alert-banner alert-yellow';
    title.textContent = 'Sem dados para hoje';
    msg.textContent   = 'Nenhum registro encontrado para a data selecionada. Acesse "Novo Lançamento" para registrar os dados.';
    return;
  }

  const pctOcioso = kpi.total > 0 ? (kpi.ocioso / kpi.total) * 100 : 0;
  const difNeg    = kpi.diferenca < 0;

  if (kpi.ocioso > 1000 || difNeg) {
    banner.className = 'alert-banner alert-red';
    title.textContent = 'Atenção Necessária — Indicadores Críticos';
    const partes = [];
    if (kpi.ocioso > 1000)
      partes.push(`alto índice de ociosidade (${kpi.ocioso.toLocaleString('pt-BR', {maximumFractionDigits:0})} km — acima do limite de 1.000 km)`);
    if (difNeg)
      partes.push('diferença negativa entre Tacom e Globus, indicando possível inconsistência nos sistemas de medição');
    msg.textContent = `Foram identificados: ${partes.join('; ')}. Recomenda-se análise imediata.`;

  } else if (kpi.ocioso > 700 || pctOcioso > 20) {
    banner.className = 'alert-banner alert-yellow';
    title.textContent = 'Operação com Atenção';
    msg.textContent   = `O KM ocioso representa ${pctOcioso.toFixed(1)}% do total rodado (${kpi.ocioso.toLocaleString('pt-BR',{maximumFractionDigits:0})} km). Monitore a evolução ao longo do dia.`;

  } else {
    banner.className = 'alert-banner alert-green';
    title.textContent = 'Operação Dentro dos Parâmetros';
    msg.textContent   = `KM ocioso em ${pctOcioso.toFixed(1)}% do total — dentro do limite aceitável. ${kpi.abastecimento > 0 ? `Abastecimento registrado: ${kpi.abastecimento.toLocaleString('pt-BR',{maximumFractionDigits:0})} L.` : 'Nenhum abastecimento registrado hoje.'} Bom desempenho operacional!`;
  }
}

// ======================== GRÁFICO DE LINHA ========================
let chartLinhaInstance = null;

function renderChartLinha(dados) {
  if (chartLinhaInstance) chartLinhaInstance.destroy();

  const ctx = document.getElementById('chartLinha').getContext('2d');
  const labels = dados.map(d => formatDayLabel(d.dia));

  chartLinhaInstance = new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: 'KM Total',
          data: dados.map(d => d.total),
          borderColor: '#3b82f6',
          backgroundColor: 'rgba(59,130,246,.08)',
          borderWidth: 2.5,
          pointRadius: 4,
          pointBackgroundColor: '#3b82f6',
          tension: 0.4,
          fill: true,
        },
        {
          label: 'KM Ocioso',
          data: dados.map(d => d.ocioso),
          borderColor: '#f59e0b',
          backgroundColor: 'rgba(245,158,11,.06)',
          borderWidth: 2,
          pointRadius: 3,
          pointBackgroundColor: '#f59e0b',
          tension: 0.4,
          fill: false,
          borderDash: [5, 3],
        },
        {
          label: 'KM Improd.',
          data: dados.map(d => d.improdutivo),
          borderColor: '#ef4444',
          backgroundColor: 'rgba(239,68,68,.05)',
          borderWidth: 2,
          pointRadius: 3,
          pointBackgroundColor: '#ef4444',
          tension: 0.4,
          fill: false,
          borderDash: [3, 3],
        },
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y.toLocaleString('pt-BR',{maximumFractionDigits:0})} km`
          }
        }
      },
      scales: {
        x: {
          grid: { color: '#f1f5f9' },
          ticks: { color: '#94a3b8', font: { size: 11 } }
        },
        y: {
          grid: { color: '#f1f5f9' },
          ticks: {
            color: '#94a3b8',
            font: { size: 11 },
            callback: v => v.toLocaleString('pt-BR') + ' km'
          },
          beginAtZero: true,
        }
      }
    }
  });
}

// ======================== GRÁFICO DE BARRAS ========================
let chartBarrasInstance = null;

function renderChartBarras(dados) {
  if (chartBarrasInstance) chartBarrasInstance.destroy();

  const ctx = document.getElementById('chartBarras').getContext('2d');
  const labels = dados.map(d => formatDayLabel(d.dia));

  // Produtivo = total - ocioso - improdutivo
  const produtivo = dados.map(d => Math.max(0, d.total - d.ocioso - d.improdutivo));

  chartBarrasInstance = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          label: 'Produtivo',
          data: produtivo,
          backgroundColor: 'rgba(34,197,94,.75)',
          borderRadius: 4,
          borderSkipped: false,
        },
        {
          label: 'Ocioso',
          data: dados.map(d => d.ocioso),
          backgroundColor: 'rgba(245,158,11,.75)',
          borderRadius: 4,
          borderSkipped: false,
        },
        {
          label: 'Improd.',
          data: dados.map(d => d.improdutivo),
          backgroundColor: 'rgba(239,68,68,.65)',
          borderRadius: 4,
          borderSkipped: false,
        },
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'bottom',
          labels: {
            color: '#64748b',
            font: { size: 11 },
            boxWidth: 12,
            boxHeight: 12,
            borderRadius: 3,
          }
        },
        tooltip: {
          callbacks: {
            label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y.toLocaleString('pt-BR',{maximumFractionDigits:0})} km`
          }
        }
      },
      scales: {
        x: {
          stacked: true,
          grid: { display: false },
          ticks: { color: '#94a3b8', font: { size: 11 } }
        },
        y: {
          stacked: true,
          grid: { color: '#f1f5f9' },
          ticks: {
            color: '#94a3b8',
            font: { size: 11 },
            callback: v => v.toLocaleString('pt-BR') + ' km'
          },
          beginAtZero: true,
        }
      }
    }
  });
}

// ======================== TABELA ========================
function renderTabela(registros, filtroAtivo) {
  const tbody = document.getElementById('tableBody');
  const info  = document.getElementById('tableInfo');

  info.textContent = filtroAtivo
    ? `${registros.length} registro(s) em ${formatDataBR(filtroAtivo)}`
    : `${registros.length} registros mais recentes`;

  if (registros.length === 0) {
    tbody.innerHTML = '<tr><td colspan="9" class="table-empty">Nenhum registro encontrado para este período.</td></tr>';
    return;
  }

  tbody.innerHTML = registros.map(r => {
    const dif    = Number(r.diferenca) || 0;
    const ocioso = Number(r.ocioso)    || 0;
    const status = getStatusLabel(ocioso, dif);

    return `
      <tr>
        <td><strong>${formatDataBR(r.data)}</strong></td>
        <td>${fmtKm(r.tacom)}</td>
        <td>${fmtKm(r.globus)}</td>
        <td>${fmtKm(r.ocioso)}</td>
        <td>${fmtKm(r.improdutivo)}</td>
        <td>${fmtKm(r.abastecimento, 'L')}</td>
        <td><strong>${fmtKm(r.total)}</strong></td>
        <td class="${dif < 0 ? 'text-red' : ''}" style="font-weight:600;">${dif >= 0 ? '+' : ''}${fmtKm(dif)}</td>
        <td><span class="badge badge-${status.cls}">${status.txt}</span></td>
      </tr>`;
  }).join('');
}

function getStatusLabel(ocioso, diferenca) {
  if (ocioso > 1000 || diferenca < 0) return { cls: 'red', txt: 'Crítico' };
  if (ocioso > 700)                    return { cls: 'yellow', txt: 'Atenção' };
  return { cls: 'green', txt: 'Normal' };
}

// ======================== HELPERS ========================
function getTodayIso() {
  return new Date().toISOString().slice(0, 10);
}

function getUltimos7Dias() {
  const dias = [];
  for (let i = 6; i >= 0; i--) {
    const d = new Date();
    d.setDate(d.getDate() - i);
    dias.push(d.toISOString().slice(0, 10));
  }
  return dias;
}

function formatDayLabel(iso) {
  const [, , dd] = iso.split('-');
  const d = new Date(iso + 'T12:00:00');
  return dd + '/' + String(d.getMonth() + 1).padStart(2, '0');
}

function formatDataBR(iso) {
  if (!iso) return '—';
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
}

function fmtKm(val, unit = 'km') {
  const n = Number(val) || 0;
  return n.toLocaleString('pt-BR', { maximumFractionDigits: 0 }) + ' ' + unit;
}

function showLoading(on) {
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
