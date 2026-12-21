"""Testes offline sobre casos sintéticos — nenhuma rede, nenhum dado real."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from transferencias_monitor.engine import aggregate, analyze, normalize

REF = "2026-12-21"


def base(**kw):
    item = {
        "id": "SINT-T", "tipo": "convênio",
        "orgao_cnpj": "00000000000100", "orgao_nome": "Órgão Sintético",
        "programa": "Programa Sintético", "proponente_cnpj": "10000000000001",
        "municipio_ibge": "9900010", "municipio": "Município Sintético",
        "uf": "SP", "valor_pactuado": 1_000_000, "valor_repassado": 800_000,
        "valor_executado": 700_000, "data_inicio": "2025-06-01",
        "data_fim_vigencia": "2027-06-01", "data_ultimo_repasse": "2026-11-01",
        "data_ultima_atualizacao": "2026-12-15",
        "prestacao_contas": "não aplicável", "situacao": "em execução",
    }
    item.update(kw)
    return item


def regras(sinais):
    return {s["regra"] for s in sinais}


class TestNormalize(unittest.TestCase):
    def test_descarta_campo_fora_do_esquema_e_dado_pessoal(self):
        item = normalize({**base(), "nome_responsavel": "Pessoa Exemplo",
                          "cpf_responsavel": "00000000000"})
        self.assertNotIn("nome_responsavel", item)
        self.assertNotIn("cpf_responsavel", item)

    def test_cpf_como_proponente_e_descartado(self):
        item = normalize(base(proponente_cnpj="123.456.789-09"))
        self.assertIsNone(item["proponente_cnpj"])

    def test_aliases_e_formatos_brasileiros(self):
        item = normalize({"nr_convenio": 42, "valor_global": "1.234.567,89",
                          "dt_fim_vigencia": "31/12/2027",
                          "cnpj_convenente": "10.000.000/0001-01"})
        self.assertEqual(item["id"], "42")
        self.assertEqual(item["valor_pactuado"], 1234567.89)
        self.assertEqual(item["data_fim_vigencia"], "2027-12-31")
        self.assertEqual(item["proponente_cnpj"], "10000000000101")


class TestRegras(unittest.TestCase):
    def test_caso_limpo_sem_sinais(self):
        self.assertEqual(analyze([base()], referencia=REF), [])

    def test_estagnado(self):
        sinais = analyze([base(data_ultimo_repasse="2024-01-01",
                               data_ultima_atualizacao="2024-02-01",
                               valor_executado=100_000)], referencia=REF)
        self.assertIn("instrumento-estagnado", regras(sinais))

    def test_vigencia_vencida_sem_prestacao(self):
        sinais = analyze([base(data_fim_vigencia="2025-01-01",
                               prestacao_contas="pendente",
                               situacao="encerrado")], referencia=REF)
        self.assertIn("vigencia-vencida-sem-prestacao", regras(sinais))

    def test_prestacao_aprovada_nao_sinaliza(self):
        sinais = analyze([base(data_fim_vigencia="2025-01-01",
                               prestacao_contas="aprovada",
                               situacao="encerrado",
                               valor_executado=1_000_000)], referencia=REF)
        self.assertNotIn("vigencia-vencida-sem-prestacao", regras(sinais))

    def test_repasse_sem_execucao(self):
        sinais = analyze([base(valor_executado=10_000)], referencia=REF)
        self.assertIn("repasse-sem-execucao", regras(sinais))

    def test_baixa_execucao_perto_do_fim(self):
        sinais = analyze([base(data_fim_vigencia="2027-02-01",
                               valor_executado=300_000)], referencia=REF)
        self.assertIn("baixa-execucao-perto-do-fim", regras(sinais))

    def test_concentracao_proponente(self):
        grupo = [base(id=f"S{i}", proponente_cnpj=f"100000000000{i:02d}",
                      valor_pactuado=v, valor_repassado=v, valor_executado=v)
                 for i, v in enumerate([5_000_000, 400_000, 300_000,
                                        300_000, 250_000, 250_000])]
        self.assertIn("concentracao-proponente",
                      regras(analyze(grupo, referencia=REF)))

    def test_grupo_pequeno_nao_sinaliza_concentracao(self):
        grupo = [base(id=f"S{i}", valor_pactuado=5_000_000,
                      valor_repassado=5_000_000, valor_executado=5_000_000)
                 for i in range(3)]
        self.assertNotIn("concentracao-proponente",
                         regras(analyze(grupo, referencia=REF)))

    def test_variacao_e_sazonalidade(self):
        repasses = [{"data": f"{ano}-{mes:02d}-15",
                     "orgao_cnpj": "00000000000100",
                     "programa": "Programa Sintético",
                     "valor": 900_000 if (ano, mes) == (2026, 11) else 100_000}
                    for ano in (2025, 2026) for mes in range(1, 12)]
        encontradas = regras(analyze([base()], repasses=repasses, referencia=REF))
        self.assertIn("variacao-atipica-serie", encontradas)
        self.assertIn("sazonalidade-quebrada", encontradas)

    def test_qualidade_do_registro(self):
        sinais = analyze([base(valor_pactuado=None, proponente_cnpj=None,
                               municipio_ibge=None)], referencia=REF)
        self.assertIn("qualidade-do-registro", regras(sinais))

    def test_todo_sinal_traz_explicacoes_legitimas(self):
        sinais = analyze([base(data_ultimo_repasse="2020-01-01",
                               data_ultima_atualizacao="2020-01-01",
                               valor_executado=0)], referencia=REF)
        self.assertTrue(sinais)
        for sinal in sinais:
            self.assertTrue(sinal["explicacoes_legitimas"])
            self.assertTrue(sinal["evidencias"])


class TestAggregate(unittest.TestCase):
    def test_agrega_por_municipio_com_taxa(self):
        grupos = aggregate([base(), base(id="S2", valor_pactuado=500_000,
                                         valor_executado=250_000)],
                           por="municipio")
        self.assertEqual(len(grupos), 1)
        self.assertEqual(grupos[0]["instrumentos"], 2)
        self.assertAlmostEqual(grupos[0]["taxa_execucao"], 950_000 / 1_500_000)

    def test_agregacao_invalida(self):
        with self.assertRaises(ValueError):
            aggregate([base()], por="parlamentar")


class TestSnapshotExemplo(unittest.TestCase):
    def test_snapshot_sintetico_roda_offline(self):
        caminho = (Path(__file__).resolve().parents[1] / "examples"
                   / "snapshot-sintetico-2026-12-21.json")
        snap = json.loads(caminho.read_text(encoding="utf-8"))
        sinais = analyze(snap["registros"], repasses=snap["repasses"],
                         referencia=snap["coletado_em"])
        self.assertEqual(len(snap["registros"]), 19)
        self.assertEqual(len(sinais), 10)
        self.assertIn("SINTÉTICO", snap["fonte"])


if __name__ == "__main__":
    unittest.main()
