# 일기장 프로그램

간단한 CLI(명령줄) 일기장 프로그램입니다.

## 실행 방법

```bash
python3 diary.py add "오늘의 제목" "오늘의 내용"
python3 diary.py list
```

## 저장 파일

기본 저장 파일은 `diary_entries.json` 입니다.
다른 경로를 사용하려면 `--db` 옵션을 사용하세요.

```bash
python3 diary.py --db my_diary.json add "제목" "내용"
python3 diary.py --db my_diary.json list
```
