"""Testes das partes que não dependem de rede: `python -m unittest fotos/test_busca.py` (da raiz do repositório)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import busca  # noqa: E402

PAGINA = {
    "props": {"pageProps": {
        "product": {"displayName": "Jaqueta Parka", "skuId": "931168194", "productId": "931168186"},
        "content": {"mainContent": [{}, {"record": {
            "attributes": {"prop.product.url": "/p/jaqueta-parka/-/A-931168186-br.lr"},
            "groupView": {"groupOne": [
                {"skuId": "931168194", "name": "Azul Médio", "refs": [
                    {"skuId": "931168215", "name": "PP"}, {"skuId": "931168207", "name": "P"}, {"skuId": "931168194", "name": "M"}]},
                {"skuId": "931168300", "name": "Preto", "refs": [{"skuId": "931168300", "name": "P"}]},
            ]},
        }}]},
    }},
}
CATALOGO = {"scraped_at": "2026-11-25T14:00:00-03:00", "products": [
    {"sku": "931168186", "image": "https://img.lojasrenner.com.br/item/931168207/zoom/3.jpg"},
    {"sku": "931168000", "image": None},
    {"sku": "931160000", "image": None},
]}


class RennerFalsa(busca.Renner):
    def pagina(self, produto):
        return busca.pagina_renner(PAGINA, produto) if produto == "931168186" else None

    def foto(self, produto, sku):
        return f"https://foto/{sku}.jpg"


def renner() -> RennerFalsa:
    catalogo = busca.Catalogo("x", baixar=lambda _: CATALOGO)
    return RennerFalsa(catalogo)


class Nome(unittest.TestCase):
    def test_modelo_da_pasta(self):
        self.assertEqual(busca.nome_do_arquivo("renner", [{"ref": "930948092", "tamanho": "p"}]), "930948092 P Renner")
        self.assertEqual(busca.nome_do_arquivo("riachuelo", [{"ref": "16581431", "tamanho": "34"}], novidade=True), "16581431 34 Riachuelo Novidade")
        self.assertEqual(
            busca.nome_do_arquivo("cea", [{"ref": "1103502", "tamanho": "P"}, {"ref": "1103507", "tamanho": "36"}], True, True),
            "1103502 P 1103507 36 Cea Novidade Multi",
        )
        self.assertEqual(busca.nome_do_arquivo("cea", [{"ref": "1041945"}]), "1041945 Cea")

    def test_sem_referencia_nao_tem_nome(self):
        with self.assertRaises(ValueError):
            busca.nome_do_arquivo("renner", [{"ref": "", "tamanho": "P"}])
        with self.assertRaises(ValueError):
            busca.nome_do_arquivo("zara", [{"ref": "123456789"}])


class LinkDaRenner(unittest.TestCase):
    def test_link_sem_sku(self):
        self.assertEqual(
            busca.link_limpo("https://www.lojasrenner.com.br/p/jaqueta/-/A-931168186-br.lr?sku=931168215#x"),
            "https://www.lojasrenner.com.br/p/jaqueta/-/A-931168186-br.lr",
        )

    def test_etiqueta_vira_codigo_da_cor(self):
        r = renner().buscar("931168215")  # etiqueta do tamanho PP
        self.assertTrue(r["achou"])
        self.assertEqual((r["ref"], r["tamanho"], r["cor"]), ("931168194", "PP", "Azul Médio"))
        self.assertEqual(r["url"], "https://www.lojasrenner.com.br/p/jaqueta-parka/-/A-931168186-br.lr")
        self.assertNotIn("?", r["url"])
        self.assertEqual([c["ref"] for c in r["cores"]], ["931168194", "931168300"])

    def test_codigo_do_aplicativo_e_link_colado(self):
        self.assertEqual(renner().buscar("931168300")["cor"], "Preto")
        colado = renner().buscar("https://www.lojasrenner.com.br/p/jaqueta-parka/-/A-931168186-br.lr?sku=931168300")
        self.assertEqual((colado["ref"], colado["tamanho"]), ("931168300", "P"))

    def test_numero_de_outra_peca_nao_e_aceito(self):
        r = renner().buscar("931168999")  # perto do produto, mas não é um tamanho dele
        self.assertFalse(r["achou"])
        self.assertEqual(r["ref"], "")

    def test_candidatos_so_abaixo_e_perto(self):
        # os do catálogo logo abaixo (o de 8 mil números abaixo fica de fora) e, por último, o próprio número
        self.assertEqual(renner().candidatos("931168215"), ["931168186", "931168000", "931168215"])
        # o número da foto do catálogo aponta direto para o produto
        self.assertEqual(renner().candidatos("931168207")[0], "931168186")


class Riachuelo(unittest.TestCase):
    def test_oito_primeiros_numeros(self):
        catalogo = busca.Catalogo("x", baixar=lambda _: {"products": [
            {"sku": "16562704", "name": "Calça - Amarelo", "url": "https://www.riachuelo.com.br/calca-16562704_sku_sku_amarelo?a=1", "image": "https://f/a.jpg"},
        ]})
        r = busca.Riachuelo(catalogo).buscar("16562704004 12")
        self.assertEqual((r["achou"], r["ref"], r["url"]), (True, "16562704", "https://www.riachuelo.com.br/calca-16562704_sku_sku_amarelo"))
        fora = busca.Riachuelo(catalogo).buscar("99999999123")
        self.assertEqual((fora["achou"], fora["ref"]), (False, "99999999"))


if __name__ == "__main__":
    unittest.main()
