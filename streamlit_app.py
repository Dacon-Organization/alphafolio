"""Streamlit Cloud 진입점 — st.navigation 멀티페이지 라우팅.

pages/ 자동 탐색 대신 st.navigation 으로 내비게이션 라벨·아이콘을 명시한다.
(자동 탐색은 진입 파일명을 'streamlit app' 으로 노출하는 문제가 있었음)
"""
import streamlit as st

pg = st.navigation([
    st.Page("home.py", title="홈", icon="🏠", default=True),
    st.Page("pages/1_📊_포트폴리오.py", title="포트폴리오", icon="📊", url_path="포트폴리오"),
    st.Page("pages/2_📈_성과분석.py", title="성과분석", icon="📈", url_path="성과분석"),
    st.Page("pages/3_⚠️_리스크.py", title="리스크", icon="⚠️", url_path="리스크"),
    st.Page("pages/4_📋_종목상세.py", title="종목상세", icon="📋", url_path="종목상세"),
    st.Page("pages/5_📄_리포트.py", title="리포트", icon="📄", url_path="리포트"),
    st.Page("pages/6_📔_매매일지.py", title="매매일지", icon="📔", url_path="매매일지"),
    st.Page("pages/7_🛠️_관리자.py", title="관리자", icon="🛠️", url_path="관리자"),
])
pg.run()
