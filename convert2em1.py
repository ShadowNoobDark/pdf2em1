import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from pypdf import PdfReader


def ler_metadados(caminho_pdf: Path) -> dict:
    reader = PdfReader(str(caminho_pdf))
    meta = reader.metadata or {}
    tamanho_bytes = caminho_pdf.stat().st_size

    return {
        "arquivo": caminho_pdf.name,
        "tamanho_mb": round(tamanho_bytes / (1024 * 1024), 2),
        "paginas": len(reader.pages),
        "criptografado": reader.is_encrypted,
        "titulo": meta.get("/Title"),
        "autor": meta.get("/Author"),
        "assunto": meta.get("/Subject"),
        "criador": meta.get("/Creator"),
        "produtor": meta.get("/Producer"),
        "criacao": meta.get("/CreationDate"),
        "modificacao": meta.get("/ModDate"),
    }


def encontrar_gs() -> str:
    for cmd in ("gs", "gswin64c", "gswin32c"):
        caminho = shutil.which(cmd)
        if caminho:
            return caminho
    raise RuntimeError(
        "Ghostscript não encontrado no PATH. Instale o 'gs' / 'gswin64c'."
    )


def rodar_ghostscript(
    gs_bin: str,
    entrada: Path,
    saida: Path,
    pdf_settings: str,
    dpi: int,
) -> None:
    comando = [
        gs_bin,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        f"-dPDFSETTINGS={pdf_settings}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        "-dDownsampleColorImages=true",
        "-dColorImageResolution=" + str(dpi),
        "-dDownsampleGrayImages=true",
        "-dGrayImageResolution=" + str(dpi),
        "-dDownsampleMonoImages=true",
        "-dMonoImageResolution=" + str(max(dpi, 150)),
        f"-sOutputFile={saida}",
        str(entrada),
    ]
    subprocess.run(comando, check=True)


def compactar_para_alvo(
    entrada: Path,
    saida: Path,
    alvo_mb: float = 1.0,
    tentativas: int = 6,
) -> dict:
    gs_bin = encontrar_gs()
    alvo_bytes = int(alvo_mb * 1024 * 1024)
    tamanho_original = entrada.stat().st_size

    if tamanho_original <= alvo_bytes:
        shutil.copy2(entrada, saida)
        return {
            "status": "ja_dentro_do_alvo",
            "tamanho_final_mb": round(saida.stat().st_size / (1024 * 1024), 2),
            "dpi_usado": None,
            "preset_usado": "copia_direta",
        }

    # Perfis ordenados do mais leve para o mais agressivo
    perfis = [
        ("/ebook", 150),
        ("/ebook", 110),
        ("/screen", 96),
        ("/screen", 72),
        ("/screen", 60),
        ("/screen", 48),
    ][:tentativas]

    melhor_arquivo = None
    melhor_tamanho = float("inf")
    melhor_cfg = None

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)

        for idx, (preset, dpi) in enumerate(perfis):
            candidato = tmp_path / f"cand_{idx}.pdf"
            rodar_ghostscript(gs_bin, entrada, candidato, preset, dpi)
            tam = candidato.stat().st_size

            # Prioriza o menor arquivo que fique <= alvo_bytes; senão, o menor possível
            if tam <= alvo_bytes and tam < melhor_tamanho:
                melhor_arquivo = candidato
                melhor_tamanho = tam
                melhor_cfg = (preset, dpi)
                # Se já ficou bem perto e abaixo do alvo (ex.: >= 75% do alvo), pode parar
                if tam >= alvo_bytes * 0.75:
                    break
            elif melhor_arquivo is None or (
                melhor_tamanho > alvo_bytes and tam < melhor_tamanho
            ):
                melhor_arquivo = candidato
                melhor_tamanho = tam
                melhor_cfg = (preset, dpi)

        shutil.copy2(melhor_arquivo, saida)

    return {
        "status": "ok" if melhor_tamanho <= alvo_bytes else "acima_do_alvo",
        "tamanho_final_mb": round(saida.stat().st_size / (1024 * 1024), 2),
        "preset_usado": melhor_cfg[0] if melhor_cfg else None,
        "dpi_usado": melhor_cfg[1] if melhor_cfg else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Lê metadados e compacta PDF para um tamanho alvo (MB)."
    )
    parser.add_argument("entrada", type=Path, help="Caminho do PDF de entrada")
    parser.add_argument(
        "-o",
        "--saida",
        type=Path,
        default=Path("pdf_compactado.pdf"),
        help="Caminho do PDF de saída",
    )
    parser.add_argument(
        "--alvo-mb",
        type=float,
        default=1.0,
        help="Tamanho alvo em MB (padrão: 1.0)",
    )
    args = parser.parse_args()

    if not args.entrada.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {args.entrada}")

    print("=== METADADOS (ANTES) ===")
    meta_antes = ler_metadados(args.entrada)
    for k, v in meta_antes.items():
        print(f"  {k}: {v}")

    res = compactar_para_alvo(args.entrada, args.saida, alvo_mb=args.alvo_mb)

    print("\n=== RESULTADO DA COMPACTAÇÃO ===")
    for k, v in res.items():
        print(f"  {k}: {v}")

    print("\n=== METADADOS (DEPOIS) ===")
    meta_depois = ler_metadados(args.saida)
    for k, v in meta_depois.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()