"""Streamlit Cloud 진입점 — src/main.main() 1회 호출.

B-01 fix: src/main.py 의 자동 호출(else: main()) 패턴 제거됨.
이 파일이 유일한 main 호출자.
"""
from src.main import main

main()
