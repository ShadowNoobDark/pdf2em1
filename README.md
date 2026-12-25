# PDF Metadata & Target-Size Compressor (2-in-1)

Script em Python para auditar metadados de PDFs (antes e depois) e compactar arquivos buscando um tamanho-alvo em MB (ex.: `1.0 MB`) via Ghostscript.

## Requisitos
- Python 3.9+
- `pip install -r requirements.txt`
- Ghostscript instalado no sistema (`gs` / `gswin64c`)

## Uso
```bash
python pdf_2em1.py documento.pdf -o documento_1mb.pdf --alvo-mb 1.0