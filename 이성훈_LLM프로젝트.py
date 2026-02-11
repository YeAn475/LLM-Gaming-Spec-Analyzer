import streamlit as st
import pandas as pd
import re
import ollama
import plotly.graph_objects as go

# --- 1. 페이지 설정 및 데이터 로드 ---
st.set_page_config(page_title="PC Spec Analyzer", page_icon="🎮", layout="wide")

@st.cache_data
def load_and_preprocess():
    file_path = '/Users/iseonghun/Desktop/LLMProject/dataset/videogame_requirements.csv'
    df = pd.read_csv(file_path)
    
    def clean_mem(value):
        if pd.isna(value) or value == '0': return 0.0
        try:
            num = re.findall(r"[-+]?\d*\.\d+|\d+", str(value))
            if not num: return 0.0
            res = float(num[0])
            if 'MB' in str(value).upper(): res /= 1024
            return res
        except: return 0.0

    core_cols = ['Name', 'Min_RAM', 'Recom_RAM', 'Min_VRAM', 'Recom_VRAM', 
                 'Min_CPU_Physical_Cores', 'Recom_CPU_Physical_Cores']
    df_sub = df[core_cols].fillna(0).copy()
    
    for col in ['Min_RAM', 'Recom_RAM', 'Min_VRAM', 'Recom_VRAM']:
        df_sub[f'{col}_Num'] = df_sub[col].apply(clean_mem)
    
    return df_sub

df_sub = load_and_preprocess()

# --- 2. 사이드바: 내 PC 사양 ---
st.sidebar.header("💻 My Specs")
user_ram = st.sidebar.selectbox("RAM (GB)", [4, 8, 12, 16, 24, 32, 64], index=3)
user_vram = st.sidebar.selectbox("VRAM (GB)", [2, 4, 6, 8, 10, 12, 16, 24], index=3)
user_cpu = st.sidebar.slider("CPU Cores", 2, 16, 6)

# --- 3. 메인 화면 ---
st.title("🎮 AI 게이밍 PC 성능 분석기")

# 검색 및 선택 로직
search_query = st.text_input("🔍 게임 이름 검색 (영문)", placeholder="예: Grand Theft Auto")

if search_query:
    filtered_list = sorted(df_sub[df_sub['Name'].str.contains(search_query, case=False, na=False)]['Name'].unique())
else:
    # 기본값으로 인기 게임이나 상위 리스트 표시
    filtered_list = sorted(df_sub['Name'].unique())

selected_game = st.selectbox(f"🎯 분석할 게임 선택 (검색 결과: {len(filtered_list)}개)", filtered_list)

# 분석/추천 버튼
col_btn1, col_btn2 = st.columns(2)

if selected_game and col_btn1.button("🚀 성능 정밀 분석 시작"):
    game_info = df_sub[df_sub['Name'] == selected_game].iloc[0]
    
    # 시각화 (레이더 차트)
    categories = ['RAM', 'VRAM', 'CPU Cores']
    user_vals = [user_ram, user_vram, user_cpu]
    req_vals = [game_info['Recom_RAM_Num'], game_info['Recom_VRAM_Num'], game_info['Recom_CPU_Physical_Cores']]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(r=user_vals, theta=categories, fill='toself', name='내 사양'))
    fig.add_trace(go.Scatterpolar(r=req_vals, theta=categories, fill='toself', name='권장 사양'))
    fig.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, max(user_vals + req_vals) + 2])), title=f"{selected_game} 비교 분석")
    st.plotly_chart(fig)

    # Gemma2 호출
    with st.spinner("AI 전문가 분석 중..."):
        summary = "원활" if all(u >= r for u, r in zip(user_vals, req_vals)) else "사양 부족"
        prompt = f"게임: {selected_game}\n내 사양: RAM {user_ram}G, VRAM {user_vram}G, CPU {user_cpu}개\n권장: RAM {game_info['Recom_RAM_Num']}G, VRAM {game_info['Recom_VRAM_Num']}G, CPU {game_info['Recom_CPU_Physical_Cores']}개\n결과: {summary}\n이 결과를 바탕으로 한국어로 전문가적인 조언을 해줘."
        
        res = ollama.chat(model='gemma2:latest', messages=[{'role': 'user', 'content': prompt}])
        st.markdown("### 📝 전문가 리포트")
        st.write(res['message']['content'])

if col_btn2.button("🔍 현재 사양으로 가능한 게임 추천"):
    recommendable = df_sub[(df_sub['Recom_RAM_Num'] <= user_ram) & (df_sub['Recom_VRAM_Num'] <= user_vram) & (df_sub['Recom_CPU_Physical_Cores'] <= user_cpu)]
    if not recommendable.empty:
        samples = recommendable.sample(min(5, len(recommendable)))
        st.write("### 🎁 추천 게임 리스트")
        for i, row in samples.iterrows():
            st.info(f"**{row['Name']}** (권장: RAM {row['Recom_RAM_Num']}GB / VRAM {row['Recom_VRAM_Num']}GB)")