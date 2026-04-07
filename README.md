# 분양상담 업무관리 프로그램

서울산 이편한세상 파크그란데 현장 기준으로 만든 간단한 업무관리 Streamlit 앱입니다.

## 지원 기능
- 팀원 2명(권율부장, 김영숙 실장) 고정 관리
- 워킹 순서 / 콜 순서 기반 고객 등록
- 콜 기록 및 고객 메모 관리
- 계약 단계 관리 (가계약 → 정계약(1차) → 2차계약금)
- 2차계약금 및 수당 지급 여부 체크
- 출근표 / 일비 관리

## 실행 방법
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## 데이터 저장
- SQLite 파일(`sales_manager.db`)에 저장됩니다.
