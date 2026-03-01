"""
# Execution Command / 실행 방법:
# 1. Install dependencies / 필요 패키지 설치:
#    pip install streamlit pandas plotly requests
# 2. Run the application / 애플리케이션 실행:
#    streamlit run app.py
"""

import streamlit as st
import pandas as pd
import json
import sqlite3
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import io
import os

# --- Page Configuration / 페이지 설정 ---
st.set_page_config(
    page_title="NemoStore Advanced Dashboard",
    page_icon="🏙️",
    layout="wide",
)

# --- Path / 경로 설정 ---
# Use relative path for portability (e.g., GitHub Deployment)
# 배포 및 이식성을 위해 상대 경로 사용
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'nemostore.db')

# --- Unit Conversion Logic / 단위 변환 로직 ---
# Value / 10 = 만원 (Value is in thousand KRW)
def to_man(val):
    if pd.isna(val): return None
    return val / 10

def to_krw(val):
    if pd.isna(val): return None
    return val * 1000

# --- Standardized Data Loading / 데이터 로딩 ---
@st.cache_data
def process_dataframe(df):
    # Derived Columns (KRW & Man-won) / 파생 컬럼 생성
    for col in ['deposit', 'monthlyRent', 'premium', 'maintenanceFee']:
        if col in df.columns:
            df[f'{col}_man'] = df[col].apply(to_man)
            df[f'{col}_krw'] = df[col].apply(to_krw)
    
    # Floor Formatting / 층수 포맷팅
    if 'floor' in df.columns:
        df['floor_display'] = df.apply(lambda x: f"지하 {abs(x['floor'])}" if x['floor'] < 0 else f"{x['floor']}층", axis=1)
    
    # Area Analysis / 면적 분석
    if 'monthlyRent_man' in df.columns and 'size' in df.columns:
        df['rent_per_sqm'] = df.apply(lambda x: x['monthlyRent_man'] / x['size'] if x['size'] > 0 else None, axis=1)
        df['total_monthly_cost_man'] = df['monthlyRent_man'] + df['maintenanceFee_man'].fillna(0)
        df['premium_to_rent'] = df.apply(lambda x: x['premium_man'] / x['monthlyRent_man'] if x['monthlyRent_man'] > 0 else None, axis=1)
    
    # Date Parsing / 날짜 파싱
    if 'createdDateUtc' in df.columns:
        df['createdDateUtc'] = pd.to_datetime(df['createdDateUtc'])
        df['created_at_display'] = df['createdDateUtc'].dt.strftime('%Y-%m-%d')
    
    return df

@st.cache_data
def load_from_db():
    if os.path.exists(DB_PATH):
        try:
            conn = sqlite3.connect(DB_PATH)
            df = pd.read_sql_query("SELECT * FROM articles", conn)
            conn.close()
            return process_dataframe(df)
        except Exception as e:
            st.error(f"Error loading from database: {e}")
    return None

# --- Fallback Data / 폴백 데이터 샘플 ---
MOCK_JSON = {
  "items": [
    {
      "id": "mock-1",
      "number": 921891,
      "title": "⭐⭐ 홍대입구 테라스 카페 (샘플)",
      "businessLargeCodeName": "휴게음식점",
      "businessMiddleCodeName": "커피점/카페",
      "priceTypeName": "임대",
      "deposit": 45000,
      "monthlyRent": 1700,
      "premium": 19000,
      "maintenanceFee": 90,
      "floor": -1,
      "groundFloor": 3,
      "size": 77.63,
      "nearSubwayStation": "홍대입구역, 도보 11분",
      "createdDateUtc": "2026-01-15T01:57:54.117614+00:00",
      "previewPhotoUrl": "https://img.nemoapp.kr/article-photos/ed82b121-5790-45e5-91aa-5d6c9cea1da1/s.jpg",
      "smallPhotoUrls": ["https://img.nemoapp.kr/article-photos/ed82b121-5790-45e5-91aa-5d6c9cea1da1/s.jpg"]
    }
  ]
}

def main():
    st.sidebar.title("🏙️ NemoStore Pro")
    st.sidebar.markdown("---")
    
    # Selection for Data Source / 데이터 소스 선택
    source = st.sidebar.radio("Data Source", ["SQLite Database (nemostore.db)", "Upload JSON File", "Fallback Sample"])
    
    df = None

    if source == "SQLite Database (nemostore.db)":
        df = load_from_db()
        if df is None:
            st.sidebar.error("Database file not found or error loading. Check path.")
        else:
            st.sidebar.success(f"Loaded {len(df)} records from DB.")
            
    elif source == "Upload JSON File":
        uploaded_file = st.sidebar.file_uploader("Upload JSON File", type=['json'])
        if uploaded_file:
            raw_data = json.load(uploaded_file)
            data_list = raw_data["items"] if isinstance(raw_data, dict) and "items" in raw_data else raw_data
            df = process_dataframe(pd.DataFrame(data_list))

    if df is None:
        if source != "Fallback Sample":
            st.sidebar.warning("Using fallback data.")
        df = process_dataframe(pd.DataFrame(MOCK_JSON["items"]))

    # --- Sidebar Filters / 사이드바 필터 ---
    st.sidebar.subheader("🔍 Filters")
    
    # 1. Business Type / 업종
    large_cat = st.sidebar.multiselect("대분류 업종", df['businessLargeCodeName'].unique(), default=df['businessLargeCodeName'].unique())
    sub_df = df[df['businessLargeCodeName'].isin(large_cat)]
    middle_cat = st.sidebar.multiselect("중분류 업종", sub_df['businessMiddleCodeName'].unique(), default=sub_df['businessMiddleCodeName'].unique())
    
    # 2. Price Type / 계약 종류
    price_types = st.sidebar.multiselect("가격 타입", df['priceTypeName'].unique(), default=df['priceTypeName'].unique())
    
    # 3. Ranges / 범위 슬라이더 (만원 단위)
    rent_range = st.sidebar.slider("월세 범위 (만원)", 0, int(df['monthlyRent_man'].max() or 1000), (0, int(df['monthlyRent_man'].max() or 1000)))
    deposit_range = st.sidebar.slider("보증금 범위 (만원)", 0, int(df['deposit_man'].max() or 10000), (0, int(df['deposit_man'].max() or 10000)))
    size_range = st.sidebar.slider("면적 범위 (㎡)", 0, int(df['size'].max() or 500), (0, int(df['size'].max() or 500)))
    
    # 4. Search / 검색
    search_q = st.sidebar.text_input("지하철역 이름 검색 (예: 홍대입구)")
    
    # Filtering Logic / 필터 적용
    mask = (
        df['businessLargeCodeName'].isin(large_cat) &
        df['businessMiddleCodeName'].isin(middle_cat) &
        df['priceTypeName'].isin(price_types) &
        (df['monthlyRent_man'] >= rent_range[0]) & (df['monthlyRent_man'] <= rent_range[1]) &
        (df['deposit_man'] >= deposit_range[0]) & (df['deposit_man'] <= deposit_range[1]) &
        (df['size'] >= size_range[0]) & (df['size'] <= size_range[1])
    )
    if search_q:
        mask &= df['nearSubwayStation'].str.contains(search_q, na=False)
        
    f_df = df[mask]

    # --- KPI Section / KPI 카드 ---
    st.title("📊 Commercial Real Estate Analytics")
    
    kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
    kpi1.metric("매물 수", f"{len(f_df)}건")
    kpi2.metric("월세 중앙값", f"{f_df['monthlyRent_man'].median():.0f}만")
    kpi3.metric("보증금 중앙값", f"{f_df['deposit_man'].median():.0f}만")
    kpi4.metric("면적 중앙값", f"{f_df['size'].median():.1f}㎡")
    kpi5.metric("㎡당 월세", f"{f_df['rent_per_sqm'].median():.2f}만")

    st.markdown("---")

    # --- Tabs / 메인 탭 ---
    tab_list, tab_analysis, tab_ranking = st.tabs(["📋 목록 (List)", "📈 가격 분석 (Analysis)", "🏆 랭킹 (Ranking)"])

    with tab_list:
        col_display = ['title', 'businessMiddleCodeName', 'monthlyRent_man', 'deposit_man', 'premium_man', 'size', 'floor_display', 'nearSubwayStation', 'created_at_display']
        selected_row = st.dataframe(
            f_df[col_display].rename(columns={
                'title': '매물명', 'businessMiddleCodeName': '업종', 'monthlyRent_man': '월세(만)', 
                'deposit_man': '보증금(만)', 'premium_man': '권리금(만)', 'size': '면적', 
                'floor_display': '층', 'nearSubwayStation': '역세권', 'created_at_display': '등록일'
            }),
            use_container_width=True,
            on_select="rerun",
            selection_mode="single-row"
        )
        
        if selected_row and len(selected_row["selection"]["rows"]) > 0:
            idx = selected_row["selection"]["rows"][0]
            item = f_df.iloc[idx]
            
            st.divider()
            d_col1, d_col2 = st.columns([1, 2])
            with d_col1:
                st.image(item['previewPhotoUrl'], caption=item['title'], use_container_width=True)
                if item['smallPhotoUrls']:
                    st.write("Gallery")
                    st.image(item['smallPhotoUrls'][:5], width=100)
            with d_col2:
                st.subheader(f"{item['title']}")
                st.write(f"**업종:** {item['businessLargeCodeName']} > {item['businessMiddleCodeName']}")
                st.write(f"**위치:** {item['nearSubwayStation']}")
                st.write(f"**규모:** {item['floor_display']} | 전용 {item['size']}㎡")
                
                # Double Price Display / 금액 이중 표기
                st.markdown(f"""
                <div style="background-color: #f0f2f6; padding: 15px; border-radius: 10px;">
                    <p style="margin:0;"><b>월세:</b> <span style="color:#fe2c54; font-size:1.2em;">{item['monthlyRent_man']:.0f}만 원</span> ({int(item['monthlyRent_krw']):,}원)</p>
                    <p style="margin:0;"><b>보증금:</b> {item['deposit_man']:.0f}만 원 ({int(item['deposit_krw']):,}원)</p>
                    <p style="margin:0;"><b>권리금:</b> {item['premium_man']:.0f}만 원 ({int(item['premium_krw']):,}원)</p>
                    <p style="margin:0;"><b>관리비:</b> {item['maintenanceFee_man']:.1f}만 원 ({int(item['maintenanceFee_krw'] or 0):,}원)</p>
                </div>
                """, unsafe_allow_html=True)

    with tab_analysis:
        metric_opt = st.selectbox("집계 지표 선택", ["monthlyRent_man", "deposit_man", "premium_man", "rent_per_sqm", "total_monthly_cost_man"])
        
        c1, c2 = st.columns(2)
        with c1:
            fig1 = px.scatter(f_df, x="size", y="monthlyRent_man", color="businessMiddleCodeName", 
                             hover_data=["title"], title="면적 vs 월세 상관관계")
            st.plotly_chart(fig1, use_container_width=True)
            
        with c2:
            fig2 = px.box(f_df, x="businessMiddleCodeName", y=metric_opt, color="businessMiddleCodeName",
                         title=f"업종별 {metric_opt} 분포")
            st.plotly_chart(fig2, use_container_width=True)
            
        fig3 = px.scatter(f_df, x="deposit_man", y="monthlyRent_man", size="size", color="businessMiddleCodeName",
                         hover_data=["title"], title="보증금 vs 월세 (크기: 면적)")
        st.plotly_chart(fig3, use_container_width=True)

    with tab_ranking:
        r_col1, r_col2, r_col3 = st.columns(3)
        with r_col1:
            st.subheader("📍 ㎡당 월세 최저 TOP 10")
            st.table(f_df.nsmallest(10, 'rent_per_sqm')[['title', 'rent_per_sqm', 'businessMiddleCodeName']])
        with r_col2:
            st.subheader("💎 월세 대비 권리금 비중 TOP 10")
            st.table(f_df.nlargest(10, 'premium_to_rent')[['title', 'premium_to_rent']])
        with r_col3:
            st.subheader("💵 고정비(월세+관리비) TOP 10")
            st.table(f_df.nlargest(10, 'total_monthly_cost_man')[['title', 'total_monthly_cost_man']])

if __name__ == "__main__":
    main()
