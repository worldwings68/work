import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

DB_PATH = Path("sales_manager.db")
TEAM_MEMBERS = ["권율부장", "김영숙 실장"]


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                work_date TEXT NOT NULL,
                member_name TEXT NOT NULL,
                is_present INTEGER NOT NULL DEFAULT 1,
                daily_fee INTEGER NOT NULL DEFAULT 0,
                note TEXT,
                UNIQUE(work_date, member_name)
            );

            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                phone TEXT,
                assigned_to TEXT NOT NULL,
                walk_order INTEGER,
                call_order INTEGER,
                status TEXT NOT NULL DEFAULT '잠재고객',
                latest_memo TEXT,
                next_call_date TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS call_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL,
                call_date TEXT NOT NULL,
                call_result TEXT NOT NULL,
                memo TEXT,
                FOREIGN KEY(customer_id) REFERENCES customers(id)
            );

            CREATE TABLE IF NOT EXISTS contracts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL,
                expected_total_price INTEGER NOT NULL DEFAULT 0,
                reservation_amount INTEGER NOT NULL DEFAULT 0,
                first_contract_amount INTEGER NOT NULL DEFAULT 0,
                second_contract_amount INTEGER NOT NULL DEFAULT 0,
                reservation_date TEXT,
                first_contract_date TEXT,
                second_contract_date TEXT,
                commission_paid INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY(customer_id) REFERENCES customers(id),
                UNIQUE(customer_id)
            );
            """
        )


def fetch_df(query: str, params: tuple = ()) -> pd.DataFrame:
    with get_conn() as conn:
        return pd.read_sql_query(query, conn, params=params)


def execute(query: str, params: tuple):
    with get_conn() as conn:
        conn.execute(query, params)
        conn.commit()


def stage_from_contract(row: pd.Series) -> str:
    if pd.notna(row.get("second_contract_date")):
        return "2차계약금납입"
    if pd.notna(row.get("first_contract_date")):
        return "정계약(1차)"
    if pd.notna(row.get("reservation_date")):
        return "가계약"
    return "미진행"


def main():
    st.set_page_config(page_title="서울산 이편한세상 파크그란데 업무관리", layout="wide")
    init_db()

    st.title("서울산 이편한세상 파크그란데 업무관리")
    st.caption("대상 인원: 권율부장 / 김영숙 실장")

    tab_dashboard, tab_customer, tab_calls, tab_contract, tab_attendance = st.tabs(
        ["대시보드", "고객관리", "콜기록", "계약관리", "출근표"]
    )

    with tab_dashboard:
        st.subheader("핵심 현황")
        customer_df = fetch_df("SELECT * FROM customers ORDER BY id DESC")
        contract_df = fetch_df(
            """
            SELECT c.customer_name, c.assigned_to, ct.*
            FROM contracts ct
            JOIN customers c ON c.id = ct.customer_id
            ORDER BY ct.id DESC
            """
        )
        attendance_df = fetch_df("SELECT * FROM attendance ORDER BY work_date DESC")

        col1, col2, col3 = st.columns(3)
        col1.metric("전체 고객수", len(customer_df))
        second_paid = 0
        commission_ready = 0
        if not contract_df.empty:
            second_paid = contract_df["second_contract_date"].notna().sum()
            commission_ready = (
                (contract_df["second_contract_date"].notna())
                & (contract_df["commission_paid"] == 0)
            ).sum()

        col2.metric("2차계약금 납입 건수", int(second_paid))
        col3.metric("수당 지급 대기 건수", int(commission_ready))

        st.markdown("#### 개인별 출근일/일비")
        if attendance_df.empty:
            st.info("출근 데이터가 없습니다.")
        else:
            summary = (
                attendance_df.groupby("member_name")
                .agg(출근일수=("is_present", "sum"), 일비합계=("daily_fee", "sum"))
                .reset_index()
            )
            st.dataframe(summary, use_container_width=True)

        st.markdown("#### 계약 진행 단계")
        if contract_df.empty:
            st.info("계약 데이터가 없습니다.")
        else:
            contract_df["진행단계"] = contract_df.apply(stage_from_contract, axis=1)
            st.dataframe(
                contract_df[
                    [
                        "customer_name",
                        "assigned_to",
                        "expected_total_price",
                        "reservation_amount",
                        "first_contract_amount",
                        "second_contract_amount",
                        "진행단계",
                        "commission_paid",
                    ]
                ],
                use_container_width=True,
            )

    with tab_customer:
        st.subheader("고객 등록")
        with st.form("add_customer"):
            name = st.text_input("고객명")
            phone = st.text_input("연락처")
            assigned = st.selectbox("담당자", TEAM_MEMBERS)
            walk_order = st.number_input("워킹 순서", min_value=1, step=1)
            call_order = st.number_input("콜 순서", min_value=1, step=1)
            status = st.selectbox("상태", ["잠재고객", "상담중", "가계약", "정계약(1차)", "2차계약금납입"])
            memo = st.text_area("메모")
            next_call = st.date_input("다음 콜 예정일", value=None)
            submitted = st.form_submit_button("등록")

        if submitted and name:
            next_call_date = next_call.isoformat() if next_call else None
            execute(
                """
                INSERT INTO customers(customer_name, phone, assigned_to, walk_order, call_order, status, latest_memo, next_call_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    phone,
                    assigned,
                    int(walk_order),
                    int(call_order),
                    status,
                    memo,
                    next_call_date,
                    date.today().isoformat(),
                ),
            )
            st.success("고객이 등록되었습니다.")

        st.markdown("#### 고객 목록")
        st.dataframe(fetch_df("SELECT * FROM customers ORDER BY call_order, walk_order"), use_container_width=True)

    with tab_calls:
        st.subheader("콜 기록")
        customers = fetch_df("SELECT id, customer_name FROM customers ORDER BY customer_name")
        if customers.empty:
            st.info("먼저 고객을 등록해 주세요.")
        else:
            id_to_name = dict(zip(customers["id"], customers["customer_name"]))
            with st.form("call_log"):
                customer_id = st.selectbox("고객", options=list(id_to_name.keys()), format_func=lambda x: id_to_name[x])
                call_date = st.date_input("통화일", value=date.today())
                result = st.selectbox("통화결과", ["부재", "관심", "방문예정", "가계약의사", "계약완료", "보류"])
                memo = st.text_area("메모")
                call_submit = st.form_submit_button("기록 저장")

            if call_submit:
                execute(
                    "INSERT INTO call_logs(customer_id, call_date, call_result, memo) VALUES (?, ?, ?, ?)",
                    (customer_id, call_date.isoformat(), result, memo),
                )
                execute(
                    "UPDATE customers SET latest_memo = ? WHERE id = ?",
                    (memo, customer_id),
                )
                st.success("콜 기록이 저장되었습니다.")

            st.dataframe(
                fetch_df(
                    """
                    SELECT cl.id, c.customer_name, cl.call_date, cl.call_result, cl.memo
                    FROM call_logs cl
                    JOIN customers c ON c.id = cl.customer_id
                    ORDER BY cl.call_date DESC, cl.id DESC
                    """
                ),
                use_container_width=True,
            )

    with tab_contract:
        st.subheader("계약 관리")
        customers = fetch_df("SELECT id, customer_name FROM customers ORDER BY customer_name")
        if customers.empty:
            st.info("먼저 고객을 등록해 주세요.")
        else:
            id_to_name = dict(zip(customers["id"], customers["customer_name"]))
            with st.form("contract_form"):
                customer_id = st.selectbox("고객 선택", options=list(id_to_name.keys()), format_func=lambda x: id_to_name[x])
                expected = st.number_input("총 분양가(예상)", min_value=0, step=1000000)
                reservation_amount = st.number_input("가계약금", min_value=0, step=100000)
                first_amount = st.number_input("정계약(1차) 납입금", min_value=0, step=100000)
                second_amount = st.number_input("2차 계약금", min_value=0, step=100000)
                reservation_date = st.date_input("가계약일", value=None)
                first_date = st.date_input("정계약(1차)일", value=None)
                second_date = st.date_input("2차계약금 납입일", value=None)
                commission_paid = st.checkbox("수당 지급 완료")
                save_contract = st.form_submit_button("저장 / 업데이트")

            if save_contract:
                execute(
                    """
                    INSERT INTO contracts(customer_id, expected_total_price, reservation_amount, first_contract_amount, second_contract_amount,
                                          reservation_date, first_contract_date, second_contract_date, commission_paid)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(customer_id) DO UPDATE SET
                        expected_total_price=excluded.expected_total_price,
                        reservation_amount=excluded.reservation_amount,
                        first_contract_amount=excluded.first_contract_amount,
                        second_contract_amount=excluded.second_contract_amount,
                        reservation_date=excluded.reservation_date,
                        first_contract_date=excluded.first_contract_date,
                        second_contract_date=excluded.second_contract_date,
                        commission_paid=excluded.commission_paid
                    """,
                    (
                        customer_id,
                        int(expected),
                        int(reservation_amount),
                        int(first_amount),
                        int(second_amount),
                        reservation_date.isoformat() if reservation_date else None,
                        first_date.isoformat() if first_date else None,
                        second_date.isoformat() if second_date else None,
                        1 if commission_paid else 0,
                    ),
                )
                if second_amount < expected * 0.1 and expected > 0:
                    st.warning("2차 계약금은 통상 총 분양가의 10% 기준입니다. 금액을 다시 확인해 주세요.")
                st.success("계약 정보가 저장되었습니다.")

            st.dataframe(
                fetch_df(
                    """
                    SELECT c.customer_name, c.assigned_to,
                           ct.expected_total_price, ct.reservation_amount,
                           ct.first_contract_amount, ct.second_contract_amount,
                           ct.reservation_date, ct.first_contract_date, ct.second_contract_date,
                           ct.commission_paid
                    FROM contracts ct
                    JOIN customers c ON c.id = ct.customer_id
                    ORDER BY ct.id DESC
                    """
                ),
                use_container_width=True,
            )

    with tab_attendance:
        st.subheader("출근표")
        with st.form("attendance_form"):
            work_date = st.date_input("출근일", value=date.today())
            member = st.selectbox("이름", TEAM_MEMBERS)
            present = st.checkbox("출근", value=True)
            fee = st.number_input("일비", min_value=0, step=10000)
            note = st.text_input("비고")
            save_attendance = st.form_submit_button("저장")

        if save_attendance:
            execute(
                """
                INSERT INTO attendance(work_date, member_name, is_present, daily_fee, note)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(work_date, member_name) DO UPDATE SET
                    is_present=excluded.is_present,
                    daily_fee=excluded.daily_fee,
                    note=excluded.note
                """,
                (work_date.isoformat(), member, 1 if present else 0, int(fee), note),
            )
            st.success("출근 정보가 저장되었습니다.")

        st.dataframe(fetch_df("SELECT * FROM attendance ORDER BY work_date DESC, member_name"), use_container_width=True)


if __name__ == "__main__":
    main()
