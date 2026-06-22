"""
Validador_Vendas.py
Validacao e correcao automatica do arquivo CSV de vendas FAT_VND.
Detecta P1 (deslocamento de colunas por tamanho faixa) e P2 (VLR_CST invalido).

Uso:
    python Validador_Vendas.py vendas_FAT_VND_20260510.csv
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import List, Tuple
from pathlib import Path
import sys


@dataclass
class ValidationResult:
    total_rows: int = 0
    valid_rows: int = 0
    invalid_rows: int = 0
    corrected_rows: int = 0
    quarantine_rows: int = 0
    issues: List[dict] = field(default_factory=list)

    @property
    def quality_rate(self) -> float:
        return self.valid_rows / self.total_rows * 100 if self.total_rows > 0 else 0


def read_csv_safe(filepath: str) -> pd.DataFrame:
    """Le o CSV com configuracoes robustas para o formato FAT_VND."""
    df = pd.read_csv(filepath, sep=";", encoding="latin-1", low_memory=False, dtype=str)
    return df


def detect_p1_column_shift(df: pd.DataFrame) -> pd.Series:
    """P1: linhas com coluna extra (Unnamed:11 preenchida)."""
    if "Unnamed: 11" not in df.columns:
        return pd.Series(False, index=df.index)
    return df["Unnamed: 11"].notna() & (df["Unnamed: 11"].str.strip() != "")


def detect_p2_invalid_numeric(df: pd.DataFrame, mask_p1: pd.Series) -> pd.Series:
    """P2: VLR_CST com duplo separador de milhar (ex: '1.126.125')."""
    vlr_numeric = pd.to_numeric(df["VLR_CST"], errors="coerce")
    return vlr_numeric.isna() & ~mask_p1


def correct_p1(df: pd.DataFrame, mask_p1: pd.Series) -> pd.DataFrame:
    """Corrige P1: reconstroi DSC_TAMANHO='X AO Y' e realinha as colunas."""
    df = df.copy()
    for idx in df[mask_p1].index:
        t_ini = df.at[idx, "DSC_TAMANHO"].strip()
        t_fim = df.at[idx, "QTD_VND"].strip()

        df.at[idx, "DSC_TAMANHO"]  = f"{t_ini} AO {t_fim}"
        df.at[idx, "QTD_VND"]      = df.at[idx, "VLR_VND"]
        df.at[idx, "VLR_VND"]      = df.at[idx, "VLR_VND_LIQ"]
        df.at[idx, "VLR_VND_LIQ"]  = df.at[idx, "VLR_CST"]
        df.at[idx, "VLR_CST"]      = df.at[idx, "Unnamed: 11"]
        df.at[idx, "Unnamed: 11"]   = None
    return df


def correct_p2(df: pd.DataFrame, mask_p2: pd.Series) -> pd.DataFrame:
    """Corrige P2: remove pontos de separador de milhar de VLR_CST."""
    df = df.copy()
    def fix_number(val):
        if pd.isna(val):
            return val
        s = str(val).strip()
        neg = s.startswith("-")
        s_abs = s.lstrip("-")
        parts = s_abs.split(".")
        if len(parts) > 2:
            fixed = "".join(parts[:-1]) + "." + parts[-1]
            return ("-" if neg else "") + fixed
        return val
    df.loc[mask_p2, "VLR_CST"] = df.loc[mask_p2, "VLR_CST"].apply(fix_number)
    return df


def cast_types(df: pd.DataFrame) -> pd.DataFrame:
    """Converte tipos apos correcoes."""
    int_cols   = ["SK_DIA", "SK_HORA", "SK_FILIAL", "SK_PRODUTO", "SK_TICKET", "QTD_VND"]
    float_cols = ["VLR_VND", "VLR_VND_LIQ", "VLR_CST"]
    for c in int_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
    for c in float_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def validate_and_fix(filepath: str) -> Tuple[pd.DataFrame, pd.DataFrame, ValidationResult]:
    result = ValidationResult()
    df = read_csv_safe(filepath)
    result.total_rows = len(df)

    mask_p1 = detect_p1_column_shift(df)
    mask_p2 = detect_p2_invalid_numeric(df, mask_p1)
    mask_invalid = mask_p1 | mask_p2

    result.invalid_rows = int(mask_invalid.sum())
    result.issues = [
        {"tipo": "P1_COLUNA_DESLOCADA",  "count": int(mask_p1.sum())},
        {"tipo": "P2_VLR_CST_INVALIDO",  "count": int(mask_p2.sum())},
    ]

    df = correct_p1(df, mask_p1)
    df = correct_p2(df, mask_p2)

    still_invalid = df["Unnamed: 11"].notna() if "Unnamed: 11" in df.columns \
        else pd.Series(False, index=df.index)

    result.corrected_rows  = result.invalid_rows - int(still_invalid.sum())
    result.quarantine_rows = int(still_invalid.sum())
    result.valid_rows      = result.total_rows - result.quarantine_rows

    df_clean      = df[~still_invalid].drop(columns=["Unnamed: 11"], errors="ignore")
    df_quarantine = df[still_invalid]

    df_clean = cast_types(df_clean)
    return df_clean, df_quarantine, result


def print_quality_report(result: ValidationResult):
    print(f"\n{'='*55}")
    print("  RELATORIO DE QUALIDADE - vendas_FAT_VND")
    print(f"{'='*55}")
    print(f"  Total de registros : {result.total_rows:>12,}")
    print(f"  Registros invalidos: {result.invalid_rows:>12,}")
    print(f"  Corrigidos         : {result.corrected_rows:>12,}")
    print(f"  Em quarentena      : {result.quarantine_rows:>12,}")
    print(f"  Taxa de qualidade  : {result.quality_rate:>11.3f}%")
    print(f"{'='*55}")
    for issue in result.issues:
        print(f"  [{issue['tipo']}]  {issue['count']:,} ocorrencias")
    print()


if __name__ == "__main__":
    filepath = sys.argv[1] if len(sys.argv) > 1 else "data/input/vendas_FAT_VND_20260510.csv"

    print(f"Processando: {filepath}")
    df_clean, df_quarantine, result = validate_and_fix(filepath)
    print_quality_report(result)

    # Saida sempre em data/output/
    out_dir = Path("data/output")
    out_dir.mkdir(parents=True, exist_ok=True)

    out_clean = out_dir / Path(filepath).name.replace(".csv", "_limpo.csv")
    out_quar  = out_dir / Path(filepath).name.replace(".csv", "_quarentena.csv")

    df_clean.to_csv(out_clean, sep=";", index=False, encoding="utf-8")
    df_quarantine.to_csv(out_quar, sep=";", index=False, encoding="utf-8")

    print(f"OK  {out_clean} ({len(df_clean):,} registros)")
    if len(df_quarantine):
        print(f"    {out_quar} ({len(df_quarantine):,} linhas aguardam revisao manual)")