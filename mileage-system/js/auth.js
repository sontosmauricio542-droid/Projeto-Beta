// ============================================================
// AUTH.JS — Lógica de autenticação (login page)
// ============================================================

import { auth } from './firebase-config.js';
import {
  signInWithEmailAndPassword,
  onAuthStateChanged
} from "https://www.gstatic.com/firebasejs/10.12.0/firebase-auth.js";

// Se já estiver logado, redireciona direto ao dashboard
onAuthStateChanged(auth, (user) => {
  if (user) {
    window.location.href = 'dashboard.html';
  }
});

const form       = document.getElementById('loginForm');
const btnText    = document.getElementById('btnLoginText');
const spinner    = document.getElementById('btnLoginSpinner');
const errorBox   = document.getElementById('loginError');
const errorMsg   = document.getElementById('loginErrorMsg');

form.addEventListener('submit', async (e) => {
  e.preventDefault();

  const email = document.getElementById('email').value.trim();
  const senha = document.getElementById('senha').value;

  if (!email || !senha) {
    showError('Preencha e-mail e senha.');
    return;
  }

  setLoading(true);

  try {
    await signInWithEmailAndPassword(auth, email, senha);
    // onAuthStateChanged irá detectar o login e redirecionar
  } catch (err) {
    setLoading(false);
    showError(friendlyError(err.code));
  }
});

function setLoading(on) {
  btnText.classList.toggle('hidden', on);
  spinner.classList.toggle('hidden', !on);
  document.getElementById('btnLogin').disabled = on;
}

function showError(msg) {
  errorMsg.textContent = msg;
  errorBox.classList.add('visible');
}

function friendlyError(code) {
  const map = {
    'auth/user-not-found':    'Usuário não encontrado.',
    'auth/wrong-password':    'Senha incorreta.',
    'auth/invalid-email':     'E-mail inválido.',
    'auth/user-disabled':     'Usuário desabilitado. Contate o administrador.',
    'auth/too-many-requests': 'Muitas tentativas. Aguarde alguns minutos.',
    'auth/invalid-credential':'Credenciais inválidas. Verifique e-mail e senha.',
    'auth/network-request-failed': 'Erro de conexão. Verifique sua internet.',
  };
  return map[code] || 'Erro inesperado. Tente novamente.';
}
