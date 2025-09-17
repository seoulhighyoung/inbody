
import streamlit as st
import pandas as pd
import numpy as np
import altair as alt

st.set_page_config(page_title="고1 InBody 대시보드 (Altair)", layout="wide")
st.title("고1 InBody 점수 대시보드 · Altair")

# ---------------------------
# Data loading
# ---------------------------
@st.cache_data
def load_default():
    try:
        return pd.read_csv("inbody_scores.csv")
    except Exception:
        return pd.DataFrame({"score": []})

uploaded = st.file_uploader("CSV 업로드 (컬럼 이름: score). 업로드하지 않으면 레포의 inbody_scores.csv를 사용합니다.", type=["csv"])
if uploaded:
    df = pd.read_csv(uploaded)
else:
    df = load_default()

if "score" not in df.columns:
    st.warning("CSV에 'score' 컬럼이 필요합니다. 예: score\n76\n60 ...")
    st.stop()

# Clean
df = df.copy()
df = df[pd.to_numeric(df["score"], errors="coerce").notna()]
df["score"] = df["score"].astype(float)

N = len(df)
if N == 0:
    st.warning("데이터가 없습니다.")
    st.stop()

# ---------------------------
# Derived metrics
# ---------------------------
mean = df["score"].mean()
median = df["score"].median()
std = df["score"].std()
min_v, max_v = df["score"].min(), df["score"].max()
p10, p25, p75, p90 = [df["score"].quantile(q) for q in [0.10,0.25,0.75,0.90]]

Q1, Q3 = p25, p75
IQR = Q3 - Q1
lower, upper = Q1 - 1.5*IQR, Q3 + 1.5*IQR
outliers = df[(df["score"] < lower) | (df["score"] > upper)]

# Grade bands
bins = [0,50,60,70,80,90,100]
labels = ["<50","50-59","60-69","70-79","80-89","90-100"]
df["band"] = pd.cut(df["score"], bins=bins, right=False, labels=labels)
band_counts = df["band"].value_counts(dropna=False).sort_index()
band_pct = (band_counts / N * 100).round(1)

# Risk flags (예시 기준)
below70 = (df["score"] < 70).sum()
above80 = (df["score"] >= 80).sum()
top10_cut = float(df["score"].quantile(0.90))
bottom10_cut = float(df["score"].quantile(0.10))

# ---------------------------
# KPI cards
# ---------------------------
a,b,c,d,e,f = st.columns(6)
a.metric("표본 수", f"{N}")
b.metric("평균", f"{mean:.1f}")
c.metric("중앙값", f"{median:.1f}")
d.metric("표준편차", f"{std:.1f}")
e.metric("최솟값", f"{min_v:.0f}")
f.metric("최댓값", f"{max_v:.0f}")

# ---------------------------
# Controls
# ---------------------------
st.sidebar.header("그래프 옵션")
maxbins = st.sidebar.slider("히스토그램 maxbins", 5, 60, 20, 1)
show_density = st.sidebar.checkbox("밀도선(스무딩) 표시", value=True)
show_mean = st.sidebar.checkbox("평균선", value=True)
show_median = st.sidebar.checkbox("중앙값선", value=True)

# ---------------------------
# Charts (Altair)
# ---------------------------

# Histogram
hist = alt.Chart(df).mark_bar().encode(
    x=alt.X("score:Q", bin=alt.Bin(maxbins=maxbins), title="Score"),
    y=alt.Y("count():Q", title="Count"),
    tooltip=[alt.Tooltip("count()", title="Count")]
).properties(height=300)

layers = [hist]

if show_density:
    density = alt.Chart(df).transform_density(
        "score", as_=["score","density"]
    ).mark_line().encode(x="score:Q", y=alt.Y("density:Q", axis=alt.Axis(title="Density")))
    layers.append(density)

if show_mean:
    mean_rule = alt.Chart(pd.DataFrame({"v":[mean]})).mark_rule().encode(x="v:Q")
    layers.append(mean_rule)

if show_median:
    median_rule = alt.Chart(pd.DataFrame({"v":[median]})).mark_rule(strokeDash=[4,4]).encode(x="v:Q")
    layers.append(median_rule)

st.subheader("분포 히스토그램")
st.altair_chart(alt.layer(*layers).resolve_scale(y="independent").properties(width="container"), use_container_width=True)

# Boxplot
st.subheader("박스플롯")
box = alt.Chart(df).mark_boxplot().encode(x=alt.X("score:Q", title="Score"))
st.altair_chart(box.properties(width="container", height=120), use_container_width=True)

# Band distribution
st.subheader("구간별 분포(비율)")
band_df = pd.DataFrame({"band": band_counts.index.astype(str), "count": band_counts.values, "pct": band_pct.values})
bar = alt.Chart(band_df).mark_bar().encode(
    x=alt.X("band:N", title="Band"),
    y=alt.Y("pct:Q", title="Ratio(%)"),
    tooltip=["band","count","pct"]
).properties(height=280)
text = bar.mark_text(dy=-6).encode(text="pct:Q")
st.altair_chart((bar + text).properties(width="container"), use_container_width=True)

# ECDF
st.subheader("누적분포 (ECDF)")
cdf_df = df.sort_values("score").reset_index(drop=True)
cdf_df["rank"] = np.arange(1, len(cdf_df)+1)
cdf_df["ecdf"] = cdf_df["rank"]/len(cdf_df)
ecdf = alt.Chart(cdf_df).mark_line().encode(
    x=alt.X("score:Q"),
    y=alt.Y("ecdf:Q", title="Cumulative probability"),
    tooltip=["score","ecdf"]
).properties(height=300)
st.altair_chart(ecdf.properties(width="container"), use_container_width=True)

# ---------------------------
# Insights
# ---------------------------
st.subheader("자동 인사이트")
modal_band = band_df.loc[band_df["count"].idxmax(), "band"]
skew_hint = "오른쪽 꼬리(상대적으로 높은 점수 쪽으로 꼬리)가 약간 있음" if mean > median else "왼쪽 꼬리(낮은 점수 쪽으로 꼬리)가 약간 있음" if mean < median else "대칭적"
risk_pct = below70 / N * 100
strong_pct = above80 / N * 100

insights = [
    f"가장 많은 학생이 속한 구간은 **{modal_band}** 입니다.",
    f"평균({mean:.1f}) vs 중앙값({median:.1f}) 비교 시 **{skew_hint}**으로 보입니다.",
    f"**70점 미만** 학생: {below70}명 ({risk_pct:.1f}%). 지도·보강 학습 대상군으로 고려하세요.",
    f"**80점 이상** 상위군: {above80}명 ({strong_pct:.1f}%). 심화 과제·리더 프로그램 대상군으로 적합합니다.",
    f"상위 10% 컷라인은 **{top10_cut:.0f}점**, 하위 10% 컷라인은 **{bottom10_cut:.0f}점**입니다.",
    f"IQR(사분위 범위): Q1={Q1:.1f}, Q3={Q3:.1f} → **IQR={IQR:.1f}**. 이상치(±1.5·IQR 규칙) 탐지: {len(outliers)}명.",
]
for s in insights:
    st.markdown(f"- {s}")

with st.expander("원시 데이터 미리보기"):
    st.dataframe(df)

# Download cleaned CSV
st.download_button("정리된 CSV 다운로드", df.to_csv(index=False).encode("utf-8"), "inbody_scores_clean.csv", "text/csv")

