#!/usr/bin/env python3
"""간단한 CLI 일기장 프로그램."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import List

DEFAULT_DB_PATH = Path("diary_entries.json")


@dataclass
class DiaryEntry:
    id: int
    created_at: str
    title: str
    content: str


class DiaryStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._entries: List[DiaryEntry] = []
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            self._entries = []
            return

        raw_entries = json.loads(self.path.read_text(encoding="utf-8"))
        self._entries = [DiaryEntry(**item) for item in raw_entries]

    def _save(self) -> None:
        payload = [asdict(entry) for entry in self._entries]
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add(self, title: str, content: str) -> DiaryEntry:
        next_id = (max((entry.id for entry in self._entries), default=0)) + 1
        entry = DiaryEntry(
            id=next_id,
            created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            title=title,
            content=content,
        )
        self._entries.append(entry)
        self._save()
        return entry

    def list_all(self) -> List[DiaryEntry]:
        return sorted(self._entries, key=lambda item: item.id)


def cmd_add(args: argparse.Namespace, store: DiaryStore) -> None:
    entry = store.add(args.title, args.content)
    print(f"✅ 일기가 저장되었습니다. (id={entry.id})")


def cmd_list(_: argparse.Namespace, store: DiaryStore) -> None:
    entries = store.list_all()
    if not entries:
        print("아직 작성된 일기가 없습니다.")
        return

    for entry in entries:
        print(f"[{entry.id}] {entry.created_at} | {entry.title}")
        print(entry.content)
        print("-" * 40)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CLI 일기장 프로그램")
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="일기 저장 파일 경로 (기본값: diary_entries.json)",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="새 일기 추가")
    add_parser.add_argument("title", help="일기 제목")
    add_parser.add_argument("content", help="일기 내용")

    subparsers.add_parser("list", help="저장된 일기 목록 보기")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    store = DiaryStore(args.db)

    if args.command == "add":
        cmd_add(args, store)
    elif args.command == "list":
        cmd_list(args, store)


if __name__ == "__main__":
    main()
