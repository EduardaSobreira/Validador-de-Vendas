# Validador de Vendas — Aidron

Desafio técnico de estágio em Engenharia de Dados.

Investigação, diagnóstico e correção automática de problemas estruturais no arquivo de integração diária de vendas `vendas_FAT_VND_20260510.csv`.

---

## Problema identificado

A integração diária de vendas começou a apresentar redução no volume de registros processados. Clientes reportaram vendas faltantes, divergências de estoque e inconsistências em indicadores.

Após análise do arquivo CSV, foram identificados dois problemas estruturais:

**P1 — Deslocamento de colunas (85 linhas)**
Tamanhos de roupa infantil eram escritos como `"29 AO 30"`. O exportador substituiu o token `AO` por `;` — o separador do CSV. Isso criou uma coluna extra e deslocou todos os campos seguintes uma posição para a direita.

```
❌ Com bug:   ...;AZUL;29;30;1;27.99;20.83;12.01
✅ Correto:   ...;AZUL;29 AO 30;1;27.99;20.83;12.01
```

**P2 — Formatação numérica inválida em VLR_CST (3 linhas)**
Valores acima de 1.000 foram exportados com duplo separador de milhar (`1.126.125` em vez de `1126.13`), tornando o campo não parseável como número.

---

## Estrutura do projeto

```
ValidadorVendasAidron/
│
├── data/
│   ├── input/
│   │   └── vendas_FAT_VND_20260510.csv   # arquivo original
│   └── output/
│       ├── vendas_FAT_VND_20260510_limpo.csv       # corrigido
│       └── vendas_FAT_VND_20260510_quarentena.csv  # inválidos
│
├── src/
│   └── Validador_Vendas.py   # script principal
│
├── apresentacao/
│   └── desafio_aidron.pptx   # apresentação do desafio
│
└── README.md
```

---

## Como executar

**Instalar dependências:**
```bash
pip install pandas numpy
```

**Rodar o validador:**
```bash
python src/Validador_Vendas.py data/input/vendas_FAT_VND_20260510.csv
```

Os arquivos de saída serão gerados automaticamente em `data/output/`.

---

## Como funciona o script

O script segue 5 etapas:

1. **Lê o CSV** com encoding `latin-1` e `dtype=str` para evitar conversões automáticas
2. **Detecta P1** verificando se a coluna `Unnamed: 11` está preenchida — sinal de coluna extra
3. **Detecta P2** tentando converter `VLR_CST` para número — falha indica formatação inválida
4. **Corrige P1** reconstituindo `"29 AO 30"` e realinhando todos os campos deslocados
5. **Corrige P2** removendo pontos de separador de milhar do campo de custo
6. **Exporta** arquivo limpo e arquivo de quarentena em `data/output/`

---

## Resultado

| Métrica | Valor |
|---|---|
| Total de registros | 1.047.970 |
| Registros inválidos | 88 |
| Corrigidos automaticamente | 88 |
| Em quarentena | 0 |
| Taxa de qualidade | 100% |

---

## Pipeline proposto

Para processar esse arquivo diariamente em produção, o pipeline seguiria esta arquitetura:

```
ERP/PDV → SFTP → Landing Zone → Validação → Tratamento → DW → BI/Estoque
```

- **Orquestração:** Apache Airflow (DAG event-driven via FileSensor)
- **Validação:** Great Expectations (schema, volume, tipos)
- **Transformação:** Python + Pandas
- **Modelagem:** dbt (camadas raw → staging → trusted → marts)
- **Armazenamento:** Cloud Storage + BigQuery
- **Monitoramento:** Alertas de qualidade via Slack + alerta de desvio de volume > 20%

---

## Tecnologias utilizadas

- Python 3.12
- Pandas
- NumPy
- VS Code
