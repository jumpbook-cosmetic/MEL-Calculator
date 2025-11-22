import streamlit as st
import pandas as pd
import numpy as np

# ---------------------------------------------------------
# 1. 정밀 화학 데이터베이스 (Ester 결합 기준)
# ---------------------------------------------------------
ACYL_MW_DB = {
    "C6": 99.15,    # Caproic acid (116.16) - OH
    "C8": 127.20,   # Caprylic acid (144.21) - OH
    "C10": 155.25,  # Capric acid (172.26) - OH
    "C12": 183.31,  # Lauric acid (200.32) - OH
    "C14": 211.36,  # Myristic acid (228.37) - OH
    "C16": 239.41,  # Palmitic acid (256.42) - OH
    "C18:0": 267.47, # Stearic acid (284.48) - OH
    "C18:1": 265.45, # Oleic acid (282.46) - OH
    "C18:2": 263.44, # Linoleic acid (280.45) - OH
    "C20": 295.52,  # Arachidic acid (312.53) - OH
    "C22": 323.57   # Behenic acid (340.58) - OH
}

MW_ACETYL_ADDITION = 42.04 

# ---------------------------------------------------------
# 2. 페이지 설정
# ---------------------------------------------------------
st.set_page_config(page_title="Custom MEL HLB Simulator", layout="wide")
st.title("🧪 정밀 MEL HLB 예측 시뮬레이터")
st.markdown("""
**에스터 결합(Ester Linkage)** 기준 분자량을 사용하여 HLB를 정밀 예측합니다.  
지방산(C6~C22) 조성과 MEL 구조 비율, 아세틸화 정도를 설정하세요.
""")

# 사이드바: 기본 설정
with st.sidebar:
    st.header("⚙️ 시뮬레이션 옵션")
    n_trials = st.number_input("시뮬레이션 횟수 (N)", value=10000, step=1000)
    process_noise = st.slider("공정 변동성 (Noise %)", 0.0, 5.0, 1.0, help="분석 오차 및 자연 변동 반영") / 100

# ---------------------------------------------------------
# 3. 데이터 입력 화면
# ---------------------------------------------------------
col_input, col_result = st.columns([1.1, 1.2], gap="large")

with col_input:
    # --- [섹션 1] MEL 구조 정보 ---
    st.subheader("1. MEL 구조 및 특성 (Structure)")
    
    # 1) MEL 헤드 분자량
    mw_head_core = st.number_input(
        "MEL Head 분자량 (g/mol)", 
        value=300.3, 
        step=0.1,
        help="Acetylation이 되지 않은 순수 Sugar Core (Mannosylerythritol)의 분자량"
    )

    st.markdown("---")

    # 2) Di/Tri 비율
    st.write("**2) MEL Type 비율 (Di vs Tri)**")
    c1, c2 = st.columns(2)
    ratio_di = c1.number_input("Di-MEL 비율 (%)", value=100.0, step=1.0) # 기본값 변경
    ratio_tri = c2.number_input("Tri-MEL 비율 (%)", value=0.0, step=1.0) # 기본값 변경
    
    if abs(ratio_di + ratio_tri - 100.0) > 0.1:
        st.error(f"합계가 {ratio_di + ratio_tri}% 입니다. 100%로 맞춰주세요.")

    st.markdown("---")

    # 3) Acetylation 정도
    st.write("**3) Acetylation (아세틸기 개수 비율)**")
    a1, a2, a3 = st.columns(3)
    acetyl_2 = a1.number_input("2개 (Di-acetyl) %", value=60.0)
    acetyl_1 = a2.number_input("1개 (Mono) %", value=30.0)
    acetyl_0 = a3.number_input("0개 (Non) %", value=10.0)

    if abs(acetyl_2 + acetyl_1 + acetyl_0 - 100.0) > 0.1:
        st.error(f"아세틸 비율 합계가 {acetyl_2 + acetyl_1 + acetyl_0}% 입니다. 100%여야 합니다.")

    st.divider()

    # --- [섹션 2] 지방산 조성 ---
    st.subheader("2. 지방산 조성 (C6 ~ C22)")
    st.info("지방산의 몰 비율(Mol %)을 입력하세요.")

    # 기본 데이터 세팅
    default_fa_data = pd.DataFrame([
        {"FattyAcid": "C6", "Mol_Ratio": 0.0},
        {"FattyAcid": "C8", "Mol_Ratio": 5.0},
        {"FattyAcid": "C10", "Mol_Ratio": 20.0},
        {"FattyAcid": "C12", "Mol_Ratio": 40.0},
        {"FattyAcid": "C14", "Mol_Ratio": 15.0},
        {"FattyAcid": "C16", "Mol_Ratio": 5.0},
        {"FattyAcid": "C18:0", "Mol_Ratio": 0.0},
        {"FattyAcid": "C18:1", "Mol_Ratio": 10.0},
        {"FattyAcid": "C18:2", "Mol_Ratio": 5.0},
        {"FattyAcid": "C20", "Mol_Ratio": 0.0},
        {"FattyAcid": "C22", "Mol_Ratio": 0.0},
    ])

    # 데이터 에디터
    edited_fa_df = st.data_editor(
        default_fa_data,
        column_config={
            "FattyAcid": st.column_config.TextColumn("지방산 종류", disabled=True),
            "Mol_Ratio": st.column_config.NumberColumn("함량 (Mol %)", format="%.1f")
        },
        hide_index=True,
        use_container_width=True,
        height=400
    )
    
    total_mol_fa = edited_fa_df["Mol_Ratio"].sum()
    if total_mol_fa == 0:
        st.caption("지방산 함량을 입력해주세요.")
    else:
        st.caption(f"지방산 조성 합계: {total_mol_fa:.1f}% (자동 정규화됨)")


# ---------------------------------------------------------
# 4. 시뮬레이션 엔진 및 결과
# ---------------------------------------------------------
with col_result:
    st.subheader("3. 예측 결과")
    
    # 실행 버튼
    btn_run = st.button("🚀 HLB 예측 실행", type="primary", use_container_width=True)

    # 유효성 검사
    valid_ratios = (abs(ratio_di + ratio_tri - 100.0) <= 0.1) and \
                   (abs(acetyl_2 + acetyl_1 + acetyl_0 - 100.0) <= 0.1) and \
                   (total_mol_fa > 0)

    if btn_run and valid_ratios:
        with st.spinner("가상 합성 중..."):
            
            # [1] 확률 분포 준비
            fa_probs = edited_fa_df["Mol_Ratio"].values / total_mol_fa
            fa_names = edited_fa_df["FattyAcid"].values
            
            # C18 이상인 지방산 인덱스 찾기 (Tri-MEL R3용)
            long_chain_indices = [i for i, name in enumerate(fa_names) 
                                  if name.startswith("C18") or name.startswith("C20") or name.startswith("C22")]
            
            # [수정됨] Tri-MEL 비율이 있을 때만 C18 유효성 검사 수행
            if ratio_tri > 0:
                if len(long_chain_indices) > 0:
                    long_chain_probs = fa_probs[long_chain_indices]
                    if long_chain_probs.sum() > 0:
                        long_chain_probs = long_chain_probs / long_chain_probs.sum()
                    else:
                        st.error("Tri-MEL 비율이 설정되었으나, C18 이상 지방산의 함량이 0%입니다. R3에 결합할 지방산이 필요합니다.")
                        st.stop()
                else:
                    st.error("Tri-MEL 비율이 설정되었으나, 입력된 지방산 목록에 C18 이상인 지방산이 없습니다.")
                    st.stop()

            # [2] 몬테카를로 샘플링
            struct_choices = np.random.choice(['Di', 'Tri'], n_trials, p=[ratio_di/100, ratio_tri/100])
            acetyl_choices = np.random.choice([2, 1, 0], n_trials, p=[acetyl_2/100, acetyl_1/100, acetyl_0/100])
            
            r1_idx = np.random.choice(len(fa_names), n_trials, p=fa_probs)
            r2_idx = np.random.choice(len(fa_names), n_trials, p=fa_probs)
            
            r1_mw = np.array([ACYL_MW_DB[fa_names[i]] for i in r1_idx])
            r2_mw = np.array([ACYL_MW_DB[fa_names[i]] for i in r2_idx])
            
            # R3 뽑기
            r3_mw = np.zeros(n_trials)
            r3_names_log = np.full(n_trials, "-", dtype=object) 
            
            tri_indices = np.where(struct_choices == 'Tri')[0]
            
            # Tri-MEL이 존재하는 경우에만 R3 샘플링 수행
            if len(tri_indices) > 0 and ratio_tri > 0:
                r3_local_idx = np.random.choice(long_chain_indices, len(tri_indices), p=long_chain_probs)
                r3_mw[tri_indices] = np.array([ACYL_MW_DB[fa_names[i]] for i in r3_local_idx])
                r3_names_log[tri_indices] = fa_names[r3_local_idx]

            # [3] 최종 분자량 및 HLB 계산
            noise = np.random.normal(1.0, process_noise, n_trials)
            
            mw_fatty_parts = (r1_mw + r2_mw + r3_mw) * noise
            mw_acetyl_parts = acetyl_choices * MW_ACETYL_ADDITION
            
            mw_tail_total = mw_fatty_parts + mw_acetyl_parts
            mw_head_total = np.full(n_trials, mw_head_core)
            
            sim_hlb = 20 * mw_head_total / (mw_head_total + mw_tail_total)
            
            # [4] 결과 시각화
            st.success("✅ 시뮬레이션 완료")
            
            m1, m2, m3 = st.columns(3)
            m1.metric("평균 HLB", f"{sim_hlb.mean():.2f}")
            m2.metric("HLB 범위 (95%)", f"{np.percentile(sim_hlb, 2.5):.2f} ~ {np.percentile(sim_hlb, 97.5):.2f}")
            m3.metric("표준편차", f"{sim_hlb.std():.3f}")
            
            # --- 0.5 단위 그래프 ---
            bins = np.arange(0, 20.5, 0.5) 
            labels = [f"{b:.1f}~{b+0.5:.1f}" for b in bins[:-1]]
            
            hist_df = pd.DataFrame(sim_hlb, columns=["HLB"])
            hist_df['Range'] = pd.cut(hist_df['HLB'], bins=bins, labels=labels, right=False)
            dist_data = hist_df['Range'].value_counts(normalize=True).sort_index() * 100
            
            st.markdown("##### HLB 분포 (0.5 단위, %)")
            st.bar_chart(dist_data)
            
            # --- 다운로드 데이터 ---
            res_df = pd.DataFrame({
                "Structure": struct_choices,
                "Acetyl_Count": acetyl_choices,
                "R1_FattyAcid": fa_names[r1_idx],
                "R2_FattyAcid": fa_names[r2_idx],
                "R3_FattyAcid": r3_names_log,
                "Tail_MW": mw_tail_total,
                "HLB": sim_hlb
            })
            
            st.download_button(
                "📥 결과 데이터 다운로드 (CSV)",
                res_df.to_csv(index=False).encode('utf-8'),
                "MEL_Advanced_Simulation.csv",
                use_container_width=True
            )
            
    elif btn_run:
        st.error("입력 비율의 합계가 맞지 않거나 지방산 데이터가 없습니다.")
