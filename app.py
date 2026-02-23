import streamlit as st
import pandas as pd
from openai import OpenAI

import re

def clean_review_text(text):

    lines = text.split("\n")
    cleaned_lines = []

    skip_owner_reply = False

    for line in lines:
        line = line.strip()

        if not line:
            skip_owner_reply = False
            continue

        # ❤️削除
        if re.search(r"❤️\d+", line):
            continue


        # 価格行削除
        if re.search(r"￥\d", line):
            continue

        # 不要メタ情報削除
        if any(x in line for x in [
            "ローカルガイド",
            "件のクチコミ",
            "枚の写真",
            "さんのクチコミ内の写真"
        ]):
            continue

        # オーナー返信開始検知
        if "（オーナー）" in line:
            skip_owner_reply = True
            continue

        if skip_owner_reply:
            continue

        cleaned_lines.append(line)

    return "\n".join(cleaned_lines)

def simple_sentiment(text):

    negative_words = [
        "まずい", "臭い", "汚い", "高い", "遅い",
        "ぬるい", "冷たい", "落ちた", "最悪",
        "解凍", "絡まない", "ベタつく", "悪い"
    ]

    positive_words = [
        "美味しい", "うまい", "最高", "満足",
        "良い", "好き", "また行きたい", "おすすめ"
    ]

    for word in negative_words:
        if word in text:
            return "悪い"

    for word in positive_words:
        if word in text:
            return "良い"

    return "中立"

import os
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

st.title("口コミ具体指摘抽出ツール（CSV版）")
import re
from datetime import datetime

st.subheader("🔹 Google口コミを直接貼り付け")

raw_text = st.text_area(
    "Google口コミページからそのままコピペしてください（複数OK）",
    height=300
)

if st.button("口コミを整形する（無料ロジック版）"):

    raw_text = clean_review_text(raw_text)
    lines = raw_text.split("\n")
    reviews = []

    current_date = None
    current_review = []

    for line in lines:
        line = line.strip()

        # 日付パターン検出
        if re.search(r"\d+\s*(週間前|か月前|日前|時間前)", line) or \
           re.search(r"\d{4}年\d+月\d+日", line):

            # 前のレビューを保存
            if current_date and current_review:
                reviews.append([ " ".join(current_review), current_date ])
                current_review = []

            current_date = line

        # 本文らしい行だけ追加
        elif line and not any(x in line for x in ["ローカルガイド", "件のクチコミ", "枚の写真", "さんのクチコミ内の写真"]):
            if current_date:
                current_review.append(line)

    # 最後のレビュー保存
    if current_date and current_review:
        reviews.append([" ".join(current_review), current_date])

    if reviews:
        df = pd.DataFrame(reviews, columns=["review_text", "date"])
        df["評価"] = df["review_text"].apply(simple_sentiment)

        st.write("整形結果")

        # 🔽 評価内訳
        st.subheader("評価内訳")
        st.write("良い:", len(df[df["評価"] == "良い"]))
        st.write("悪い:", len(df[df["評価"] == "悪い"]))
        st.write("中立:", len(df[df["評価"] == "中立"]))

        # 🔽 色付け関数
        def color_sentiment(val):
            if val == "悪い":
                return "background-color: #ffcccc"
            elif val == "良い":
                return "background-color: #ccffcc"
            else:
                return "background-color: #f0f0f0"

        styled_df = df.style.applymap(color_sentiment, subset=["評価"])
        st.dataframe(styled_df)

    else:
        st.warning("口コミを検出できませんでした")
uploaded_file = st.file_uploader("CSVファイルをアップロード", type=["csv"])

if uploaded_file is not None:
    df = pd.read_csv(uploaded_file, encoding="utf-8-sig")

    st.write("アップロードデータ確認")
    st.dataframe(df.head())

    if st.button("具体的な指摘を抽出する"):
        results = []

        for _, row in df.iterrows():
            review = row["review_text"]

            prompt = f"""
            以下の口コミから、具体的な問題点や指摘を抽出してください。
            抽象的な感想は除外してください。

            口コミ:
            {review}
            """

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
            )

            extracted = response.choices[0].message.content
            results.append(extracted)

        df["抽出された指摘"] = results

        st.write("抽出結果")
        st.dataframe(df)