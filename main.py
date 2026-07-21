import re

import requests
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title="전국 고령화 단계구분도", layout="wide")

POP_URL = "https://raw.githubusercontent.com/greatsong/modudata/main/data/population_yearly.csv.gz"
GEOJSON_URL = "https://raw.githubusercontent.com/greatsong/modudata/main/data/boundaries/sigungu_kr.geojson"
TARGET_YEAR = 2026


@st.cache_data(show_spinner="인구 데이터를 불러오는 중...")
def load_population() -> pd.DataFrame:
    df = pd.read_csv(POP_URL, compression="gzip")
    return df


@st.cache_data(show_spinner="시군구 경계 데이터를 불러오는 중...")
def load_geojson() -> dict:
    resp = requests.get(GEOJSON_URL, timeout=30)
    resp.raise_for_status()
    return resp.json()


def build_sigungu_ratio(df: pd.DataFrame) -> pd.DataFrame:
    # 대상 연도만 선택
    df_year = df[df["연도"] == TARGET_YEAR].copy()

    # 동 코드(10자리)의 앞 5자리 = 시군구 코드
    df_year["시군구코드"] = df_year["코드"].astype(str).str.zfill(10).str[:5]

    # '계_'로 시작하는 나이별 전체 인구 열
    total_cols = [c for c in df_year.columns if c.startswith("계_")]

    # 65세 이상 열('계_65세' ~ '계_100세 이상')만 추출
    elderly_cols = []
    for c in total_cols:
        m = re.search(r"(\d+)", c)
        if m and int(m.group(1)) >= 65:
            elderly_cols.append(c)

    df_year["총인구"] = df_year[total_cols].sum(axis=1)
    df_year["고령인구"] = df_year[elderly_cols].sum(axis=1)

    grouped = (
        df_year.groupby("시군구코드", as_index=False)
        .agg(
            총인구=("총인구", "sum"),
            고령인구=("고령인구", "sum"),
            시도=("시도", "first"),
            시군구=("시군구", "first"),
        )
    )
    grouped["고령화율"] = grouped["고령인구"] / grouped["총인구"] * 100
    return grouped


def main():
    st.title("전국 시군구별 고령화 단계구분도")
    st.caption(f"{TARGET_YEAR}년 6월 주민등록인구 기준, 65세 이상 인구 비율(%)")

    df = load_population()
    geojson = load_geojson()
    ratio_df = build_sigungu_ratio(df)

    fig = go.Figure(
        go.Choropleth(
            geojson=geojson,
            locations=ratio_df["시군구코드"],
            z=ratio_df["고령화율"],
            featureidkey="properties.코드",
            colorscale="Reds",
            marker_line_color="white",
            marker_line_width=0.4,
            customdata=ratio_df[["시군구", "고령화율"]],
            hovertemplate="<b>%{customdata[0]}</b><br>고령화율: %{customdata[1]:.1f}%<extra></extra>",
            colorbar_title="고령화율(%)",
        )
    )

    fig.update_geos(
        visible=False,
        fitbounds="locations",
        bgcolor="rgba(0,0,0,0)",
    )
    fig.update_layout(
        margin={"r": 0, "t": 0, "l": 0, "b": 0},
        height=750,
        geo=dict(bgcolor="rgba(0,0,0,0)"),
        paper_bgcolor="rgba(0,0,0,0)",
    )

    st.plotly_chart(fig, use_container_width=True)

    with st.expander("시군구별 고령화율 표 보기"):
        st.dataframe(
            ratio_df[["시도", "시군구", "시군구코드", "고령화율"]]
            .sort_values("고령화율", ascending=False)
            .reset_index(drop=True)
        )


if __name__ == "__main__":
    main()
