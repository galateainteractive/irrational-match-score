import streamlit as st
import pandas as pd
import numpy as np
from scipy.io import wavfile
import io
import matplotlib.pyplot as plt

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(page_title="Irrational_Match_Score_v2.3", layout="centered")

# --- STATE MANAGEMENT ---
if 'clave_seed' not in st.session_state:
    st.session_state.clave_seed = 42

# --- CSS CYBERPUNK & DARK MODE TOTAL ---
st.markdown("""
<style>
    /* 1. FORÇAR FUNDO PRINCIPAL */
    .stApp {
        background-color: #0e1117;
        color: #ccffcc;
    }

    /* 2. FORÇAR BARRA LATERAL (SIDEBAR) */
    [data-testid="stSidebar"] {
        background-color: #000000; /* Preto absoluto na lateral */
        border-right: 1px solid #39ff14; /* Borda neon separando */
    }

    /* Fontes e Cores Globais */
    body, .stMarkdown, .stButton, .stSelectbox, .stSlider, .stTable, .stCheckbox, .stNumberInput {
        font-family: 'Courier New', Courier, monospace !important;
    }
    h1, h2, h3 {
        color: #39ff14 !important;
        text-shadow: 0 0 5px #39ff14;
        text-transform: uppercase;
    }
    
    /* Botões Gerais */
    div.stButton > button {
        background-color: #0e1117;
        color: #39ff14;
        border: 1px solid #39ff14;
        width: 100%;
        font-weight: bold;
        transition: all 0.3s;
    }
    div.stButton > button:hover {
        background-color: #39ff14;
        color: #000;
        box-shadow: 0 0 10px #39ff14;
    }
    
    /* Botão de Download específico */
    div.stDownloadButton > button {
        background-color: #111;
        color: #00ffff;
        border: 1px solid #00ffff;
        width: 100%;
        font-weight: bold;
    }
    div.stDownloadButton > button:hover {
        background-color: #00ffff;
        color: #000;
        box-shadow: 0 0 10px #00ffff;
    }
    
    /* Textos e Labels */
    p, label, .stCaption, .stMetricLabel {
        color: #ccffcc !important;
    }
    div[data-testid="stMetricValue"] {
        color: #39ff14 !important;
    }
    
    /* Ajustes de Layout */
    .stPyplot { text-align: center; }
    audio { filter: invert(100%) sepia(100%) saturate(500%) hue-rotate(80deg); }
</style>
""", unsafe_allow_html=True)

# --- TÍTULO PRINCIPAL ---
st.title("> Irrational_Match_Score v2.3")

# --- SIDEBAR ---
with st.sidebar:
    st.header(":: SYSTEM_CONFIG ::")
    bpm = st.number_input("TEMPO [BPM]", value=85, step=1)
    
    st.divider()
    st.header(":: AUDIO_MIXER ::")
    vol_trad = st.slider("CH_1: GRID_LEVEL", 0.0, 1.0, 0.5)
    vol_irr = st.slider("CH_2: CYCLE_LEVEL", 0.0, 1.0, 0.8)
    
    st.divider()
    st.header(":: RHYTHM_GENERATOR ::")
    usar_clave = st.checkbox("ATIVAR MODO CLAVE (GROOVE)", value=False)
    if usar_clave:
        if st.button("[ GEN_NEW_SEED ]"):
            st.session_state.clave_seed = np.random.randint(0, 99999)
        st.caption(f"SEED: {st.session_state.clave_seed}")
        st.info("ℹ️ Visual mostra notas ativas vs. fantasmas.")
    else:
        st.info("ℹ️ Modo FULL: Todas as notas ativas.")

    st.divider()
    st.header(":: EXPORT_AUDIO ::")
    export_loops = st.number_input("REPETIÇÕES (LOOPS):", min_value=1, max_value=64, value=8, step=1)
    download_placeholder = st.empty()

    st.divider()
    st.header(":: MONITOR ::")
    tocar_auto = st.checkbox("AUTOPLAY_LOOP (PREVIEW)", value=True)

# --- FUNÇÕES ---
def parse_fracao(f_str):
    if '/' in f_str:
        n, d = f_str.split('/')
        return int(n), int(d)
    else:
        return int(float(f_str)), 1

def gerar_audio(bpm, segments, lista_fracoes_str, vol_t, vol_i, seed, usar_clave, num_loops=4):
    taxa_amostragem = 44100
    rng = np.random.default_rng(seed)
    
    ms_seminima = 60000 / bpm
    segundos_seminima = ms_seminima / 1000
    segundos_semibreve = segundos_seminima * 4
    
    duracao_um_ciclo = 0
    for n, d in segments:
        duracao_um_ciclo += (n / d) * segundos_semibreve
        
    duracao_total = duracao_um_ciclo * num_loops
    num_amostras = int(round(duracao_total * taxa_amostragem))
    audio_mix = np.zeros(num_amostras)
    
    def criar_bip(freq, duracao_ms=50, tipo="sqr", amp=1.0):
        t = np.linspace(0, duracao_ms/1000, int(taxa_amostragem * duracao_ms/1000), False)
        envelope = np.linspace(1, 0, len(t)) 
        if tipo == "sin": onda = np.sin(2 * np.pi * freq * t) * envelope
        elif tipo == "sqr": onda = np.sign(np.sin(2 * np.pi * freq * t)) * envelope * 0.3
        elif tipo == "saw": onda = (2 * (t * freq - np.floor(t * freq + 0.5))) * envelope * 0.5
        return onda * amp

    if vol_t > 0:
        bip_acento = criar_bip(800, 80, "sqr", amp=1.0) 
        bip_fraco = criar_bip(400, 40, "sqr", amp=0.6)
        
        for loop_idx in range(num_loops):
            offset_tempo_loop = loop_idx * duracao_um_ciclo
            tempo_acumulado_no_loop = 0
            for seg_n, seg_d in segments:
                duracao_batida = (1/seg_d) * segundos_semibreve
                for i in range(seg_n):
                    posicao_tempo = offset_tempo_loop + tempo_acumulado_no_loop + (i * duracao_batida)
                    idx = int(posicao_tempo * taxa_amostragem)
                    som = bip_acento if i == 0 else bip_fraco
                    if idx < num_amostras:
                        end_idx = min(idx + len(som), num_amostras)
                        audio_mix[idx:end_idx] += som[:end_idx-idx] * vol_t
                tempo_acumulado_no_loop += (seg_n / seg_d) * segundos_semibreve

    if vol_i > 0:
        bip_head = criar_bip(1500, 60, "saw", amp=1.0) 
        bip_body = criar_bip(1500, 30, "sin", amp=0.5) 
        
        for loop_idx in range(num_loops):
            offset_tempo_loop = loop_idx * duracao_um_ciclo
            tempo_acumulado = 0 
            for f_str in lista_fracoes_str:
                num, den = parse_fracao(f_str)
                duracao_sub = (1 / den) * segundos_semibreve
                passo_acento = max(1, int(round(den / 4)))
                for i in range(num):
                    tempo_abs = offset_tempo_loop + tempo_acumulado
                    idx = int(tempo_abs * taxa_amostragem)
                    is_acento = (i % passo_acento == 0)
                    tocar = True if not usar_clave else (True if is_acento else (rng.random() > 0.5))
                    som_escolhido = bip_head if is_acento else bip_body

                    if tocar and idx < num_amostras:
                        end_idx = min(idx + len(som_escolhido), num_amostras)
                        audio_mix[idx:end_idx] += som_escolhido[:end_idx-idx] * vol_i
                    tempo_acumulado += duracao_sub

    max_val = np.max(np.abs(audio_mix))
    if max_val > 0: audio_mix = audio_mix / max_val * 32000
    audio_mix = audio_mix.astype(np.int16)
    virtual_file = io.BytesIO()
    wavfile.write(virtual_file, taxa_amostragem, audio_mix)
    return virtual_file

def plot_rhythm_visualizer(segments, lista_fracoes_str, seed, usar_clave):
    rng = np.random.default_rng(seed)
    plt.style.use('dark_background')
    fig, ax = plt.subplots(figsize=(10, 2.5))
    fig.patch.set_facecolor('#0e1117') 
    ax.set_facecolor('#0e1117')
    
    # GRID
    grid_x, grid_y, grid_sizes, grid_colors = [], [], [], []
    tempo_acumulado_grid = 0
    for seg_n, seg_d in segments:
        duracao_batida = 1 / seg_d
        for i in range(seg_n):
            pos = tempo_acumulado_grid + (i * duracao_batida)
            grid_x.append(pos)
            grid_y.append(1)
            if i == 0:
                grid_sizes.append(180) 
                grid_colors.append('#00ffff')
            else:
                grid_sizes.append(60)
                grid_colors.append('#008888')
        tempo_acumulado_grid += (seg_n / seg_d)
        ax.axvline(x=tempo_acumulado_grid, ymin=0.6, ymax=0.9, color='#004444', linestyle=':', linewidth=1)

    ax.plot([0, tempo_acumulado_grid], [1, 1], color='#004444', lw=1, zorder=1)
    ax.scatter(grid_x, grid_y, s=grid_sizes, c=grid_colors, zorder=2, edgecolors='white', linewidths=0.5)
    ax.axvline(x=tempo_acumulado_grid, color='#00ffff', linestyle='--', alpha=0.3)
    ax.text(tempo_acumulado_grid, 1.3, 'GRID END', color='#00ffff', fontsize=8, ha='center')

    # CYCLE
    tempo_acumulado = 0
    for f_str in lista_fracoes_str:
        num, den = parse_fracao(f_str)
        duracao_sub = 1 / den
        passo_acento = max(1, int(round(den / 4)))
        for i in range(num):
            pos = tempo_acumulado + (i * duracao_sub)
            is_acento = (i % passo_acento == 0)
            tocar = True if not usar_clave else (True if is_acento else (rng.random() > 0.5))
            is_ghost = not tocar if usar_clave else False
            if tocar:
                ax.scatter(pos, 0, s=120 if is_acento else 30, c='#39ff14' if is_acento else '#115511', zorder=2)
            elif is_ghost:
                ax.scatter(pos, 0, s=30, facecolors='none', edgecolors='#004400', linewidths=1, zorder=2, alpha=0.6)
        tempo_acumulado += (num * duracao_sub)
        
    ax.plot([0, tempo_acumulado], [0, 0], color='#113311', lw=1, zorder=1)
    ax.axvline(x=tempo_acumulado, color='#39ff14', linestyle='--', alpha=0.5)
    ax.text(tempo_acumulado, -0.4, 'CYCLE END', color='#39ff14', fontsize=8, ha='center')

    ax.set_ylim(-0.8, 1.8)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(['CYCLE', 'GRID'], fontsize=12, fontname='Courier New', color='white', fontweight='bold')
    ax.set_xticks([]) 
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['bottom'].set_visible(False)
    ax.spines['left'].set_visible(False)
    
    return fig

# --- INPUT ---
st.subheader("1. INPUT_DATA_STREAM")
input_fracoes = st.text_input("Enter Fraction Sequence:", "20/20 3/20 3/8")

try:
    fracoes_str = input_fracoes.split()
    valores = [parse_fracao(f)[0]/parse_fracao(f)[1] for f in fracoes_str]
    soma_ciclo = sum(valores)
    
    # --- ALGORITMO DE BUSCA ADAPTATIVO ---
    sugestoes = []
    
    # Função de Busca Interna
    def run_search(tolerance_min, tolerance_max):
        matches = []
        def check(segments):
            soma_racional = sum([n/d for n, d in segments])
            if soma_racional == 0: return
            ratio = soma_ciclo / soma_racional
            
            if tolerance_min <= ratio <= tolerance_max:
                drift_semibreve = soma_ciclo - soma_racional
                drift_ms = drift_semibreve * 4 * (60000 / bpm)
                razao_pct = ratio * 100
                vibe = "[SYNC]" if abs(drift_ms) < 20 else ("[LAG]" if drift_ms > 0 else "[RUSH]")
                
                # Tag de "Loose" se for a busca expandida
                tag_extra = ""
                if not (0.97 <= ratio <= 1.03):
                    tag_extra = " [LOOSE]"
                
                seg_texts = [f"{n}/{d}" for n, d in segments]
                full_sig = " + ".join(seg_texts)
                label = f"TS: {full_sig} | FILL: {razao_pct:.1f}% | ERR: {int(drift_ms)}ms {vibe}{tag_extra}"
                
                matches.append({
                    "TIME_SIG": full_sig, "LABEL": label, "FILL_RATE": f"{razao_pct:.2f}%",
                    "OFFSET_MS": f"{int(drift_ms)}", "STATUS": vibe + tag_extra,
                    "Erro_Abs": abs(drift_ms), "Segments": segments
                })

        # Níveis de busca
        for n in range(1, 13): check([(n, 4)])
        for n in range(3, 16): 
            if n % 2 != 0: check([(n, 8)])
        bases = [(3, 4), (4, 4), (5, 4), (6, 4)]
        tails = [(1, 8), (2, 8), (3, 8), (1, 16), (2, 16), (3, 16), (4, 16), (5, 16)]
        for b in bases:
            for t in tails: check([b, t])
        
        return matches

    # 1ª Tentativa: Zona Dourada (3%)
    sugestoes = run_search(0.97, 1.03)
    
    # 2ª Tentativa: Zona Expandida (5%) se não achou nada
    expanded_search = False
    if not sugestoes:
        expanded_search = True
        sugestoes = run_search(0.95, 1.05)

    if sugestoes:
        df = pd.DataFrame(sugestoes).sort_values(by="Erro_Abs")
        
        if expanded_search:
            st.warning("⚠️ NO STRICT MATCHES FOUND. EXPANDING TOLERANCE TO 5%...")
        
        st.divider()
        col_sel1, col_sel2 = st.columns([2, 1])
        with col_sel1:
            st.subheader("2. TARGET_SELECTION")
            opcao_selecionada = st.selectbox("SELECT TIME SIGNATURE:", options=df["LABEL"].tolist(), index=0)
        
        escolha = df[df["LABEL"] == opcao_selecionada].iloc[0]
        
        # VISUAL & AUDIO
        st.divider()
        st.markdown("### > VISUAL_ALIGNMENT")
        fig_viz = plot_rhythm_visualizer(escolha['Segments'], fracoes_str, st.session_state.clave_seed, usar_clave)
        st.pyplot(fig_viz)

        with col_sel2:
            st.write("") 
            st.write("") 
            if tocar_auto:
                st.caption(f"🔊 PREVIEW: {escolha['TIME_SIG']}")
                wav_file = gerar_audio(bpm, escolha['Segments'], fracoes_str, vol_trad, vol_irr, 
                                     st.session_state.clave_seed, usar_clave, num_loops=4)
                st.audio(wav_file, format='audio/wav', loop=True, autoplay=True)
            else:
                st.markdown("`[MUTED]`")

        # DOWNLOAD
        wav_export = gerar_audio(bpm, escolha['Segments'], fracoes_str, vol_trad, vol_irr, 
                               st.session_state.clave_seed, usar_clave, num_loops=export_loops)
        nome_sig = escolha['TIME_SIG'].replace("/", "-").replace(" + ", "_plus_")
        nome_arquivo = f"IMScore_{nome_sig}_{bpm}BPM.wav"
        
        with download_placeholder:
            st.download_button(label=f"[ DOWNLOAD WAV ] ({export_loops} LOOPS)", data=wav_export, 
                             file_name=nome_arquivo, mime="audio/wav")

        # RELATORIO
        st.divider()
        st.markdown(f"### > ANALYSIS_REPORT: {escolha['TIME_SIG']}")
        st.code(df[["TIME_SIG", "FILL_RATE", "OFFSET_MS", "STATUS"]].head(5).to_string(index=False), language="text")
        
        drift_val = int(escolha['OFFSET_MS'])
        cor = "orange" if drift_val > 0 else "red"
        if drift_val == 0: st.success(">> RESULT: PERFECT SYNCHRONIZATION DETECTED.")
        else: st.markdown(f"<span style='color:{cor}'> >> RESULT: OFFSET {drift_val}ms </span>", unsafe_allow_html=True)
            
    else:
        st.error("❌ NO MATCHES FOUND EVEN IN EXPANDED ZONE (95%-105%). TRY ADJUSTING CYCLE.")

except Exception as e:
    st.error(f"FATAL_ERROR: {e}")
