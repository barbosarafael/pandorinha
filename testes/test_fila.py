"""Fila de pedidos. O Claude é falso: nada aqui gasta consumo nem toca em painel/dados/."""
import json, unittest

import test_pedido  # põe painel/ no caminho dos imports
import fila, pedido, servidor


class Fila(test_pedido.Base):
    def textos(self):
        return [x["texto"] for x in fila.ver()]

    def test_ordem_sem_mudar_o_atual_e_apos_religar(self):
        pedido.pedir("atual")
        antes = self.terminar()
        fila.por("um")
        fila.por("  dois ")
        self.assertEqual(pedido.situacao(), antes)
        pedido.encerrar()
        pedido.restaurar()
        self.assertEqual(self.textos(), ["um", "dois"])

    def test_remover_apaga_so_aquele(self):
        for texto in ("um", "um", "dois"):
            fila.por(texto)
        segundo = fila.ver()[1]["id"]
        fila.remover(segundo)
        self.assertEqual(self.textos(), ["um", "dois"])
        with self.assertRaisesRegex(pedido.Recusado, "já não está"):
            fila.remover(segundo)

    def test_comecar_so_o_primeiro_e_so_sai_se_aceito(self):
        fila.por("um")
        fila.por("dois")
        primeiro, segundo = (x["id"] for x in fila.ver())
        with self.assertRaisesRegex(pedido.Recusado, "primeiro"):
            fila.comecar(segundo, True)
        pedido.pedir("atual")
        self.terminar()
        with self.assertRaisesRegex(pedido.Recusado, "Já há um pedido"):
            fila.comecar(primeiro, True)
        self.assertEqual(self.textos(), ["um", "dois"])
        pedido.descartar(pedido.situacao()["id"])
        fila.comecar(primeiro, True)
        s = self.terminar()
        self.assertEqual((s["pedido"], s["situacao"]), ("um", "pronto"))
        self.assertEqual(self.textos(), ["dois"])

    def test_texto_vazio_e_arquivo_ilegivel(self):
        with self.assertRaises(pedido.Recusado):
            fila.por("   ")
        fila.arquivo().write_text("quebrado")
        self.assertIsNone(fila.ver())
        with self.assertRaisesRegex(pedido.Recusado, "ler a fila"):
            fila.por("um")
        self.assertEqual(fila.arquivo().read_text(), "quebrado")


class PelaTela(test_pedido.SoOPainel):
    def postar(self, caminho, dados, senha=True):
        extra = {"X-Senha": servidor.SENHA} if senha else {}
        return self.chamar("POST", caminho, json.dumps(dados), **self.certos(), **extra)[0]

    def visto(self, **cabecalhos):
        return json.loads(self.chamar("GET", "/pedido.json", **cabecalhos)[1])

    def test_a_fila_so_funciona_com_a_senha(self):
        self.falso(servidor.ciclo, "esquecer")
        self.falso(servidor, "conferir_terminal_livre")
        for caminho in ("/fila", "/fila-remover", "/fila-comecar"):
            self.assertEqual(self.postar(caminho, {"texto": "um", "id": "a"}, senha=False), 403)
        self.assertEqual(fila.ver(), [])
        self.assertEqual(self.postar("/fila", {"texto": "um"}), 200)
        self.assertNotIn("fila", self.visto())
        self.assertNotIn("fila", self.visto(**{"X-Senha": "errada"}))
        [item] = self.visto(**{"X-Senha": servidor.SENHA})["fila"]
        self.assertEqual(item["texto"], "um")
        self.assertEqual(self.postar("/fila-comecar", {"id": item["id"]}), 200)
        self.pedir.assert_called_once_with("um", True)
        self.assertEqual(fila.ver(), [])

    def test_com_imagem_nao_guarda(self):
        self.assertEqual(self.postar("/fila", {"texto": "um", "imagens": ["aaaa"]}), 409)
        self.assertEqual(fila.ver(), [])


# Só os testes desta classe: os herdados já rodam em test_pedido.
for _nome in [n for n in dir(test_pedido.SoOPainel) if n.startswith("test_")]:
    setattr(PelaTela, _nome, None)


if __name__ == "__main__":
    unittest.main()
