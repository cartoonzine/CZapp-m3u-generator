"""
🇧🇷🇵🇹🇪🇸🌎 Listas por país/idioma para o Cartoonzine (português e espanhol).

Roda DEPOIS dos geradores originais: lê as listas que eles já escreveram em playlists/
(plutotv_*, plex_*, samsungtvplus_*, roku_all, tubi_all) e monta as listas cz_*.m3u.

  • Serviços com grade do país (Pluto TV BR/MX/AR/CL/ES, Plex MX/ES, Samsung ES) entram inteiros.
  • Serviços só dos EUA (Samsung US, Plex US, Roku, Tubi) entram só com os canais em espanhol
    ou português, reconhecidos pelo nome e pela descrição/programação do canal.
  • Nenhum desses serviços tem grade de Portugal: cz_portugal.m3u = canais em português.
  • O Pluto TV só tem grade própria de México e Argentina (a "cl" da fonte vem com canais do Canadá, em inglês,
    e fica de fora): América do Sul usa a da Argentina; América Central e Caribe, a do México.
"""
import gzip
import json
import logging
import os
import re
from io import BytesIO

import requests

OUTPUT_DIR = "playlists"
MJH = "https://github.com/matthuisman/i.mjh.nz/raw/refs/heads/master/{}/.channels.json.gz"
EPG = "https://github.com/matthuisman/i.mjh.nz/raw/master/{}/{}.xml.gz"
logger = logging.getLogger(__name__)

# ---------- idioma do canal ----------
SO_ES = set('el los del y una por es su al lo pero muy también hay qué película películas noticias está están usted'.split())
SO_PT = set('os do da dos das em é um não você também filmes série séries notícias está estão ao na nas'.split())
EN = set('the and of to is in with your you a for on are from all this that it at by an be its watch best new more their our'.split())
NOME_ES = re.compile(r'\b(español|espanol|en vivo|novelas?|telenovelas?|cine|noticias|deportes|películas|peliculas|clásicos|clasicos|comedia|univision|telemundo|estrella|azteca|televisa|caracol|venevisi[oó]n|canela|vix|latino|latina)\b', re.I)
NOME_PT = re.compile(r'\b(português|portugues|brasil|em português)\b', re.I)
EM_ES = re.compile(r'\b(en español|en espanol|in spanish|spanish[- ]language)\b', re.I)


def idioma(nome, texto=''):
    """'es' | 'pt' | 'en' | '' (não sabe)."""
    p = re.sub(r'[^\wÀ-ÿ]+', ' ', (texto or '').lower()).split()
    if len(p) >= 6:
        es = sum(w in SO_ES for w in p)
        pt = sum(w in SO_PT for w in p)
        en = sum(w in EN for w in p)
        if es >= 2 and es > pt and es > en * 0.8:
            return 'es'
        if pt >= 2 and pt > es and pt > en * 0.8:
            return 'pt'
        if en >= 2:
            if NOME_PT.search(nome or ''):
                return 'pt'
            if EM_ES.search(f'{nome} {texto}'):
                return 'es'
            return 'en'
    if NOME_PT.search(nome or ''):
        return 'pt'
    if NOME_ES.search(nome or '') or EM_ES.search(nome or ''):
        return 'es'
    return ''


# ---------- leitura ----------
def _json_gz(servico):
    try:
        r = requests.get(MJH.format(servico), timeout=60)
        r.raise_for_status()
        return json.load(gzip.GzipFile(fileobj=BytesIO(r.content)))
    except Exception as e:
        logger.warning(f"cz: sem dados de {servico}: {e}")
        return {}


def _ler_m3u(nome):
    """[(extinf, url, atributos)] de playlists/<nome>; [] se não existir."""
    caminho = os.path.join(OUTPUT_DIR, nome)
    if not os.path.isfile(caminho):
        return []
    out, ext = [], None
    with open(caminho, encoding='utf-8') as f:
        for linha in f:
            linha = linha.rstrip('\n')
            if linha.startswith('#EXTINF'):
                ext = linha
            elif ext and linha and not linha.startswith('#'):
                attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', ext))
                attrs['_nome'] = ext.rsplit(',', 1)[-1].strip()
                out.append((ext, linha, attrs))
                ext = None
    return out


def _com_grupo(ext, grupo):
    grupo = grupo.replace('"', "'")
    if 'group-title="' in ext:
        return re.sub(r'group-title="[^"]*"', f'group-title="{grupo}"', ext)
    return ext.replace('#EXTINF:-1 ', f'#EXTINF:-1 group-title="{grupo}" ', 1)


def _textos_por_id():
    """id do canal → texto (descrição + programação) dos serviços só dos EUA, para achar o idioma."""
    textos = {}
    st = _json_gz('SamsungTVPlus')
    for cid, c in ((st.get('regions') or {}).get('us', {}).get('channels') or {}).items():
        textos[cid] = c.get('description', '')
    rk = _json_gz('Roku')
    for cid, c in (rk.get('channels') or {}).items():
        textos[cid] = c.get('description', '')
    px = _json_gz('Plex')
    for cid, c in (px.get('channels') or {}).items():
        textos[cid] = ' '.join(p[1] for p in (c.get('programs') or [])[:15] if isinstance(p, (list, tuple)) and len(p) > 1 and isinstance(p[1], str))
    return textos


# ---------- montagem ----------
SERVICOS_EUA = [('samsungtvplus_us.m3u', 'Samsung TV Plus'), ('plex_us.m3u', 'Plex'), ('roku_all.m3u', 'Roku Channel'), ('tubi_all.m3u', 'Tubi')]

PAISES_LATAM = {   # arquivo: (rótulo, grade do Pluto TV)
    'mexico': ('México', 'mx'), 'argentina': ('Argentina', 'ar'), 'chile': ('Chile', 'ar'),
    'colombia': ('Colombia', 'ar'), 'peru': ('Perú', 'ar'), 'venezuela': ('Venezuela', 'ar'),
    'equador': ('Ecuador', 'ar'), 'bolivia': ('Bolivia', 'ar'), 'paraguai': ('Paraguay', 'ar'), 'uruguai': ('Uruguay', 'ar'),
    'costa_rica': ('Costa Rica', 'mx'), 'panama': ('Panamá', 'mx'), 'guatemala': ('Guatemala', 'mx'), 'honduras': ('Honduras', 'mx'),
    'el_salvador': ('El Salvador', 'mx'), 'nicaragua': ('Nicaragua', 'mx'), 'republica_dominicana': ('República Dominicana', 'mx'),
    'porto_rico': ('Puerto Rico', 'mx'), 'cuba': ('Cuba', 'mx'),
}


def _escrever(nome, epgs, canais):
    vistos, linhas = set(), [f'#EXTM3U url-tvg="{",".join(dict.fromkeys(epgs))}"\n']
    for ext, url, _ in canais:
        if url in vistos:
            continue
        vistos.add(url)
        linhas += [ext + '\n', url + '\n']
    with open(os.path.join(OUTPUT_DIR, nome), 'w', encoding='utf-8') as f:
        f.write(''.join(linhas))
    return len(vistos)


def _servico(arquivo, rotulo):
    """canais inteiros de uma grade, com grupo 'Serviço · categoria'."""
    return [(_com_grupo(e, f"{rotulo} · {a.get('group-title') or 'Canais'}"), u, a) for e, u, a in _ler_m3u(arquivo)]


def generate_cz_latino():
    textos = _textos_por_id()
    eua = {'es': [], 'pt': []}
    for arquivo, rotulo in SERVICOS_EUA:
        for e, u, a in _ler_m3u(arquivo):
            lg = idioma(a.get('tvg-name') or a['_nome'], textos.get(a.get('tvg-id', ''), ''))
            if lg in eua:
                eua[lg].append((_com_grupo(e, f"{rotulo} · {'Español' if lg == 'es' else 'Português'}"), u, dict(a, _servico=rotulo)))
    epg_eua = [EPG.format('SamsungTVPlus', 'us'), EPG.format('Plex', 'us'), EPG.format('Roku', 'all'),
               'https://raw.githubusercontent.com/cartoonzine/CZapp-m3u-generator/main/playlists/tubi_epg.xml']
    feito = {}

    # 🇧🇷 / 🇵🇹 português
    pt = _servico('plutotv_br.m3u', 'Pluto TV') + eua['pt']
    for nome in ('cz_brasil.m3u', 'cz_portugal.m3u'):
        feito[nome] = _escrever(nome, [EPG.format('PlutoTV', 'br')] + epg_eua, pt)

    # 🇪🇸 Espanha
    feito['cz_espanha.m3u'] = _escrever('cz_espanha.m3u', [EPG.format('PlutoTV', 'es'), EPG.format('SamsungTVPlus', 'es'), EPG.format('Plex', 'es')],
                                        _servico('plutotv_es.m3u', 'Pluto TV') + _servico('samsungtvplus_es.m3u', 'Samsung TV Plus') + _servico('plex_es.m3u', 'Plex'))

    # 🌎 latinos: grade do Pluto do país (ou Latinoamérica) + Plex México + canais em espanhol dos EUA
    plex_mx = _servico('plex_mx.m3u', 'Plex')
    todos = []
    for chave, (rotulo, grade) in PAISES_LATAM.items():
        canais = _servico(f'plutotv_{grade}.m3u', 'Pluto TV') + plex_mx + eua['es']
        feito[f'cz_{chave}.m3u'] = _escrever(f'cz_{chave}.m3u', [EPG.format('PlutoTV', grade), EPG.format('Plex', 'mx')] + epg_eua, canais)
    for grade, rotulo in (('mx', 'México'), ('ar', 'Argentina')):
        todos += [(_com_grupo(e, f'{rotulo} · Pluto TV'), u, a) for e, u, a in _ler_m3u(f'plutotv_{grade}.m3u')]
    todos += [(_com_grupo(e, 'México · Plex'), u, a) for e, u, a in _ler_m3u('plex_mx.m3u')]
    todos += [(_com_grupo(e, f"EUA · {a['_servico']}"), u, a) for e, u, a in eua['es']]
    feito['cz_latinos_todos.m3u'] = _escrever('cz_latinos_todos.m3u', [EPG.format('PlutoTV', g) for g in ('mx', 'ar')] + [EPG.format('Plex', 'mx')] + epg_eua, todos)
    feito['cz_espanhol_eua.m3u'] = _escrever('cz_espanhol_eua.m3u', epg_eua, eua['es'])

    logger.info('cz: ' + ' · '.join(f'{k} {v}' for k, v in feito.items()))
    print(f"CZ: {len(feito)} listas · espanhol dos EUA: {len(eua['es'])} canais · português dos EUA: {len(eua['pt'])}")
