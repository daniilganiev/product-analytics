#!/usr/bin/env bash
# Скачивает публичные датасеты в data/.
# Оригиналы: Olist — https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce (CC BY-NC-SA 4.0),
# A/B-тест — учебный датасет Udacity «Analyze A/B Test Results».
# Здесь берутся зеркала с GitHub, чтобы не нужен был аккаунт Kaggle.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
git clone -q --depth 1 https://github.com/Aditya-Prasad1107/olist_dataset_csv.git "$tmp/olist"
git clone -q --depth 1 https://github.com/aleromar/ABTesting.git "$tmp/ab"
mkdir -p data/olist data/ab
cp "$tmp"/olist/*.csv data/olist/
cp "$tmp"/ab/ab_data.csv "$tmp"/ab/countries.csv data/ab/
rm -rf "$tmp"
echo "Готово: $(ls data/olist | wc -l) файлов Olist, A/B-датасет в data/ab"
