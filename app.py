import streamlit as st
import re
import json
import base64
import uuid
import requests
from html.parser import HTMLParser

# 1. Configuração da página DEVE ser a primeira instrução do Streamlit
st.set_page_config(
    page_title="Gerador de HTML - RecordPlus",
    page_icon="📄",
    layout="wide"
)

# 2. Configurações e segredos do GitHub
GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
GITHUB_REPO = st.secrets.get("GITHUB_REPO", "paolivsantos/gerador-recordplus")
GITHUB_BRANCH = st.secrets.get("GITHUB_BRANCH", "main")
ARQUIVO_JSON_GITHUB = "rascunhos.json"

st.title("Gerador de HTML Dinâmico - RecordPlus")
st.write("Crie e ajuste o conteúdo da página estruturando seções, listas, tabelas e FAQs de forma simples.")

# ---------------------------------------------------------
# FUNÇÕES DE INTEGRAÇÃO COM O GITHUB (Padrão Automático)
# ---------------------------------------------------------
def carregar_do_github():
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return None, None
    
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{ARQUIVO_JSON_GITHUB}?ref={GITHUB_BRANCH}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json"
    }
    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            file_data = response.json()
            file_content = base64.b64decode(file_data["content"]).decode("utf-8")
            return json.loads(file_content), file_data.get("sha")
        elif response.status_code == 404:
            return None, None
        else:
            return None, None
    except Exception:
        return None, None

def salvar_no_github(dados_dict):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        st.error("Credenciais do GitHub não configuradas.")
        return False
    
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{ARQUIVO_JSON_GITHUB}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json"
    }
    
    _, sha_atual = carregar_do_github()
    
    json_str = json.dumps(dados_dict, ensure_ascii=False, indent=4)
    content_encoded = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")
    
    payload = {
        "message": "Atualização automática de rascunhos via Gerador RecordPlus [skip ci]",
        "content": content_encoded,
        "branch": GITHUB_BRANCH
    }
    if sha_atual:
        payload["sha"] = sha_atual
        
    try:
        response = requests.put(url, headers=headers, json=payload)
        if response.status_code in [200, 201]:
            return True
        else:
            err_msg = response.json().get('message', response.text)
            st.error(f"Erro ao salvar alteração no GitHub: {err_msg}")
            return False
    except Exception as e:
        st.error(f"Erro de conexão com o GitHub: {e}")
        return False

def aplicar_e_sintonizar(novo_dict):
    """Atualiza o estado e sincroniza automaticamente no GitHub com feedback visual"""
    st.session_state.rascunhos = novo_dict
    sucesso_git = salvar_no_github(novo_dict)

    if sucesso_git:
        st.toast("Alteração salva e sincronizada no GitHub com sucesso!", icon="🚀")
    st.rerun()

def garantir_ids_faq(rascunhos_dict):
    """Garante que categorias e perguntas do F.A.Q. tenham IDs estáveis para keys do Streamlit"""
    faq_data = rascunhos_dict.get("F.A.Q.", {})
    for cat in faq_data.get("secoes", []):
        if "_id" not in cat:
            cat["_id"] = uuid.uuid4().hex[:8]
        for p in cat.get("perguntas", []):
            if "_id" not in p:
                p["_id"] = uuid.uuid4().hex[:8]

# ---------------------------------------------------------
# INICIALIZAÇÃO DO ESTADO GLOBAL
# ---------------------------------------------------------
if 'rascunhos' not in st.session_state:
    dados_git, _ = carregar_do_github()
    if dados_git:
        st.session_state.rascunhos = dados_git
    else:
        st.session_state.rascunhos = {
            "Aviso de Privacidade": {"titulo": "Aviso de Privacidade RecordPlus", "secoes": []},
            "Termos de Uso": {"titulo": "Termos de Uso RecordPlus", "secoes": []},
            "Contrato de Assinatura": {"titulo": "Contrato de Assinatura RecordPlus", "secoes": []},
            "F.A.Q.": {"titulo": "F.A.Q.", "secoes": []}
        }
    garantir_ids_faq(st.session_state.rascunhos)
else:
    garantir_ids_faq(st.session_state.rascunhos)

if 'status_salvamento' not in st.session_state:
    st.session_state.status_salvamento = "Sincronizado com a nuvem ☁️"

# ---------------------------------------------------------
# PARSER PARA IMPORTAR HTML EXISTENTE
# ---------------------------------------------------------
class HTMLSecaoParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titulo_principal = ""
        self.secoes = []
        self._current_tag = None
        self._current_data = []
        self._titulo_secao_atual = ""
        self._conteudo_secao_atual = []
        self._em_h1 = False
        self._em_h3 = False

    def handle_starttag(self, tag, attrs):
        self._current_tag = tag
        if tag == 'h1':
            self._em_h1 = True
        elif tag == 'h3':
            self._em_h3 = True
            if self._titulo_secao_atual or self._conteudo_secao_atual:
                self.secoes.append({
                    'tipo': 'texto',
                    'titulo': self._titulo_secao_atual,
                    'conteudo': '\n'.join(self._conteudo_secao_atual).strip()
                })
                self._titulo_secao_atual = ""
                self._conteudo_secao_atual = []
        self._current_data = []

    def handle_endtag(self, tag):
        conteudo_tag = "".join(self._current_data).strip()
        if tag == 'h1':
            self._em_h1 = False
            self.titulo_principal = conteudo_tag
        elif tag == 'h3':
            self._em_h3 = False
            self._titulo_secao_atual = conteudo_tag
        elif tag == 'p' and not self._em_h3 and not self._em_h1:
            if conteudo_tag:
                self._conteudo_secao_atual.append(conteudo_tag)
        elif tag == 'li':
            if conteudo_tag:
                self._conteudo_secao_atual.append(f"- {conteudo_tag}")
        self._current_data = []
        self._current_tag = None

    def handle_data(self, data):
        if data:
            self._current_data.append(data)

    def fechar(self):
        if self._titulo_secao_atual or self._conteudo_secao_atual:
            self.secoes.append({
                'tipo': 'texto',
                'titulo': self._titulo_secao_atual,
                'conteudo': '\n'.join(self._conteudo_secao_atual).strip()
            })

def importar_html_para_estado(html_str):
    parser = HTMLSecaoParser()
    parser.feed(html_str)
    parser.fechar()
    
    titulo = parser.titulo_principal.strip() if parser.titulo_principal else "Documento RecordPlus"
    secoes = parser.secoes if parser.secoes else []
    return titulo, secoes

# ---------------------------------------------------------
# FUNÇÃO DE CONVERSÃO DE TEXTO
# ---------------------------------------------------------
def formatar_markdown_para_html(texto):
    texto = re.sub(r'\[(.*?)\]\((.*?)\)', r'<a href="\2" target="_blank">\1</a>', texto)
    texto = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', texto)
    texto = re.sub(r'(?<!\w)_(.+?_)(?!\w)', r'<u>\1</u>', texto)
    texto = re.sub(r'\*(.*?)\*', r'<i>\1</i>', texto)
    return texto

def converter_texto_para_html(texto):
    if not texto:
        return ""
    
    linhas = texto.split('\n')
    html_linhas = []
    nivel_lista = 0

    for linha in linhas:
        espacos_liderantes = len(linha) - len(linha.lstrip(' '))
        linha_strip = linha.strip()

        is_item = linha_strip.startswith('- ') or linha_strip.startswith('* ')

        if is_item:
            item_texto = formatar_markdown_para_html(linha_strip[2:])

            if espacos_liderantes >= 2:
                if nivel_lista == 1:
                    html_linhas.append('<ul>')
                    nivel_lista = 2
                elif nivel_lista == 0:
                    html_linhas.append('<ul><ul>')
                    nivel_lista = 2
                html_linhas.append(f'    <li>{item_texto}</li>')
            else:
                if nivel_lista == 2:
                    html_linhas.append('</ul></ul>')
                    nivel_lista = 1
                elif nivel_lista == 0:
                    html_linhas.append('<ul>')
                    nivel_lista = 1
                html_linhas.append(f'    <li>{item_texto}</li>')
            continue
        else:
            if nivel_lista > 0:
                if nivel_lista == 2:
                    html_linhas.append('</ul></ul>')
                else:
                    html_linhas.append('</ul>')
                nivel_lista = 0

        if not linha_strip:
            continue

        linha_fmt = formatar_markdown_para_html(linha)
        html_linhas.append(f'<p>{linha_fmt}</p>')

    if nivel_lista > 0:
        if nivel_lista == 2:
            html_linhas.append('</ul></ul>')
        else:
            html_linhas.append('</ul>')

    return '\n'.join(html_linhas)

# ---------------------------------------------------------
# BARRA LATERAL
# ---------------------------------------------------------
with st.sidebar:
    st.header("Configurações")
    
    st.info("☁️ Sincronizado automaticamente com o GitHub!")

    tipo_pagina = st.selectbox(
        "Selecione o Modelo de Página",
        ["Aviso de Privacidade", "Termos de Uso", "Contrato de Assinatura", "F.A.Q."],
        key="unique_tipo_pagina_selectbox"
    )
    
    dados_atuais = st.session_state.rascunhos[tipo_pagina]

    titulo_principal = st.text_input(
        "Título Principal da Página", 
        value=dados_atuais["titulo"], 
        key=f"tit_principal_{tipo_pagina}"
    )
    
    if titulo_principal != dados_atuais["titulo"]:
        st.session_state.rascunhos[tipo_pagina]["titulo"] = titulo_principal
        aplicar_e_sintonizar(st.session_state.rascunhos)
    
    st.divider()

    json_str = json.dumps(st.session_state.rascunhos, ensure_ascii=False, indent=4)
    st.download_button(
        label="📥 Baixar Backup JSON",
        data=json_str,
        file_name="rascunhos_recordplus.json",
        mime="application/json",
        use_container_width=True,
    )

    st.divider()
    
    if tipo_pagina != "F.A.Q.":
        with st.expander("📥 Importar HTML Existente"):
            html_importado_input = st.text_area("Cole o código HTML anterior aqui", key=f"imp_{tipo_pagina}", height=100)
            if st.button("Carregar Dados do HTML", key=f"btn_imp_{tipo_pagina}", use_container_width=True):
                if html_importado_input:
                    novo_tit, novas_sec = importar_html_para_estado(html_importado_input)
                    st.session_state.rascunhos[tipo_pagina]["titulo"] = novo_tit
                    if novas_sec:
                        st.session_state.rascunhos[tipo_pagina]["secoes"] = novas_sec
                    aplicar_e_sintonizar(st.session_state.rascunhos)
                else:
                    st.warning("Cole o HTML no campo acima.")

    st.divider()
    
    with st.expander("💡 Guia Rápido de Formatação", expanded=True):
        st.markdown("""
- **Negrito**: `**texto**`
- **Itálico**: `*texto*`
- **Sublinhado**: `_texto_`
- **Links**: `[Texto do Link](url)`
- **Listas**: Inicie com `- ` ou `* ` (**com espaço**).
        """)

secoes_ativas = st.session_state.rascunhos[tipo_pagina]["secoes"]

# ---------------------------------------------------------
# CON
