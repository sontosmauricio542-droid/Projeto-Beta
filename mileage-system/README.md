# KM Operacional — Sistema de Controle de Quilometragem

Sistema web profissional para controle de quilometragem operacional de transporte. Substitui planilhas manuais por um dashboard moderno com alertas inteligentes, gráficos de evolução e registro simplificado.

---

## Funcionalidades

- **Login** com Firebase Authentication (e-mail + senha)
- **Dashboard** com KPIs em tempo real (KM Total, Ocioso, Abastecimento, Diferença)
- **Alertas automáticos** por cor (verde / amarelo / vermelho)
- **Resumo do dia** gerado automaticamente com análise textual
- **Gráfico de linha** — evolução dos últimos 7 dias
- **Gráfico de barras** — KM Produtivo vs Ocioso vs Improdutivo
- **Formulário de lançamento** com cálculo automático de Total e Diferença
- **Filtro por data** no dashboard e na tabela
- **Design responsivo** (desktop e mobile)

---

## Estrutura do Projeto

```
mileage-system/
├── index.html          # Tela de login
├── dashboard.html      # Dashboard principal
├── lancamento.html     # Formulário de lançamento
├── css/
│   └── style.css       # Todos os estilos
└── js/
    ├── firebase-config.js  # Configuração do Firebase (EDITAR AQUI)
    ├── auth.js             # Lógica de autenticação
    ├── dashboard.js        # Lógica do dashboard
    └── lancamento.js       # Lógica do formulário
```

---

## Como Conectar ao Firebase

### 1. Criar o Projeto no Firebase

1. Acesse [https://console.firebase.google.com](https://console.firebase.google.com)
2. Clique em **"Adicionar projeto"** e siga os passos
3. No menu lateral, vá em **"Configurações do projeto"** (ícone de engrenagem)
4. Role até **"Seus apps"** e clique em **"</> Web"**
5. Registre o app e copie o objeto `firebaseConfig`

### 2. Editar `js/firebase-config.js`

Substitua os valores de exemplo pelos seus:

```javascript
const firebaseConfig = {
  apiKey:            "AIzaSy...",
  authDomain:        "meu-projeto.firebaseapp.com",
  projectId:         "meu-projeto",
  storageBucket:     "meu-projeto.appspot.com",
  messagingSenderId: "123456789",
  appId:             "1:123456789:web:abc..."
};
```

### 3. Ativar o Firestore

1. No Firebase Console → **"Firestore Database"**
2. Clique em **"Criar banco de dados"**
3. Escolha **"Começar no modo de teste"** (para desenvolvimento)
4. Selecione a região mais próxima (ex: `southamerica-east1`)

### 4. Ativar a Autenticação

1. No Firebase Console → **"Authentication"**
2. Clique em **"Primeiros passos"**
3. Ative o provedor **"E-mail/senha"**

### 5. Criar Usuários

1. Em **Authentication → Usuários**, clique em **"Adicionar usuário"**
2. Crie ao menos dois usuários:
   - `admin@suaempresa.com` / senha segura → Administrador
   - `operacional@suaempresa.com` / senha segura → Operacional

> **Dica de perfis:** O sistema identifica o perfil pelo e-mail. Se o e-mail contiver "admin", exibe "Administrador". Customize a lógica em `dashboard.js` e `lancamento.js` na função `initUserUI()` conforme sua necessidade.

### 6. Regras de Segurança do Firestore (Produção)

Substitua as regras de teste no Firestore pelas regras abaixo para produção:

```
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /registros/{doc} {
      allow read, write: if request.auth != null;
    }
  }
}
```

---

## Como Rodar Localmente

Como o projeto usa **ES Modules** (`type="module"`), você precisa de um servidor HTTP local (não funciona abrindo o arquivo diretamente no browser).

### Opção 1 — VS Code Live Server (recomendado)

1. Instale a extensão **"Live Server"** no VS Code
2. Clique com botão direito em `index.html`
3. Selecione **"Open with Live Server"**

### Opção 2 — Python (sem instalação extra)

```bash
# Python 3
cd mileage-system
python3 -m http.server 8080
# Acesse: http://localhost:8080
```

### Opção 3 — Node.js / npx

```bash
cd mileage-system
npx serve .
# Acesse o endereço exibido no terminal
```

### Opção 4 — PHP

```bash
cd mileage-system
php -S localhost:8080
```

---

## Regras de Negócio

| Indicador | Verde | Amarelo | Vermelho |
|-----------|-------|---------|----------|
| KM Ocioso | ≤ 700 km | 701 – 1.000 km | > 1.000 km |
| Diferença (Tacom − Globus) | Positiva | — | Negativa |
| % Ocioso / Total | ≤ 15% | 15% – 25% | > 25% |

**Total** = Tacom + Globus  
**Diferença** = Tacom − Globus  
**Produtivo** = Total − Ocioso − Improdutivo

---

## Estrutura do Banco de Dados (Firestore)

**Coleção:** `registros`

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `data` | string | Data no formato `YYYY-MM-DD` |
| `turno` | string | `integral`, `manha`, `tarde` ou `noite` |
| `tacom` | number | KM registrado pelo Tacom |
| `globus` | number | KM registrado pelo Globus (GPS) |
| `ocioso` | number | KM em modo ocioso |
| `improdutivo` | number | KM improdutivo |
| `abastecimento` | number | Litros abastecidos |
| `obs` | string | Observações livres |
| `total` | number | `tacom + globus` (calculado) |
| `diferenca` | number | `tacom - globus` (calculado) |
| `timestamp` | Timestamp | Data/hora de criação (serverTimestamp) |

---

## Deploy para Produção (Firebase Hosting)

```bash
# Instalar Firebase CLI
npm install -g firebase-tools

# Login
firebase login

# Inicializar (dentro da pasta mileage-system)
firebase init hosting

# Deploy
firebase deploy --only hosting
```

---

## Tecnologias Utilizadas

- HTML5 + CSS3 (sem frameworks CSS)
- JavaScript ES Modules (vanilla, sem build tools)
- Firebase v10 (Firestore + Authentication) via CDN
- Chart.js v4 via CDN

---

## Suporte

Em caso de dúvidas sobre configuração do Firebase, consulte a [documentação oficial](https://firebase.google.com/docs).
