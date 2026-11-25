/**
 * Porta de entrada do Drive para o site de fotos (fotos/servidor.py).
 *
 * Cole este arquivo em https://script.google.com (projeto novo), troque a CHAVE por uma frase longa só sua
 * e implante como "App da Web": executar como "Eu", acesso "Qualquer pessoa".
 * O endereço que o Google mostrar no fim vai na variável DRIVE_WEBHOOK_URL do site, e a CHAVE em DRIVE_TOKEN.
 *
 * Só faz duas coisas, e só com a CHAVE certa:
 *   salvar   — cria a foto na pasta, com o nome recebido
 *   procurar — lista os nomes dos arquivos da pasta que têm a referência
 * Nunca apaga, move nem renomeia nada.
 */
const PASTA = '1896_wvkkgg6VZKx4KjwWO0aBD8n0se94';
const CHAVE = 'TROQUE-POR-UMA-FRASE-LONGA-SO-SUA';

function doPost(e) {
  let saida;
  try {
    const pedido = JSON.parse(e.postData.contents);
    if (CHAVE.indexOf('TROQUE') === 0 || CHAVE.length < 20) throw new Error('troque a CHAVE no script (20 caracteres ou mais)');
    if (pedido.token !== CHAVE) throw new Error('chave errada');
    const pasta = DriveApp.getFolderById(PASTA);
    if (pedido.acao === 'salvar') {
      const nome = String(pedido.nome || '').trim();
      if (!/^\d{6,12}[ \w&.\-]*$/.test(nome)) throw new Error('nome fora do modelo');
      if (!/^image\/(jpeg|png|webp|heic|heif)$/.test(pedido.tipo)) throw new Error('tipo de arquivo não aceito');
      const foto = Utilities.newBlob(Utilities.base64Decode(pedido.dados), pedido.tipo, nome);
      const arquivo = pasta.createFile(foto);
      arquivo.setName(nome); // sem isso o Drive pode acrescentar a extensão ao nome
      saida = { ok: true, id: arquivo.getId(), nome: arquivo.getName(), url: arquivo.getUrl() };
    } else if (pedido.acao === 'procurar') {
      const ref = String(pedido.ref || '');
      if (!/^\d{6,12}$/.test(ref)) throw new Error('referência inválida');
      const nomes = [];
      const achados = pasta.searchFiles("title contains '" + ref + "' and trashed = false");
      while (achados.hasNext() && nomes.length < 20) nomes.push(achados.next().getName());
      saida = { ok: true, nomes: nomes };
    } else {
      throw new Error('ação desconhecida');
    }
  } catch (erro) {
    saida = { ok: false, erro: String(erro.message || erro) };
  }
  return ContentService.createTextOutput(JSON.stringify(saida)).setMimeType(ContentService.MimeType.JSON);
}
