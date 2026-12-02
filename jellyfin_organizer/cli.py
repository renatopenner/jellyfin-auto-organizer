"""Command-line interface for Jellyfin Auto Organizer."""

import argparse
import logging
from pathlib import Path
import sys

from .client import JellyfinClient
from .config import Config
from .organizer import JellyfinOrganizer


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="jellyfin-organizer",
        description="Categoriza e corrige capas, sinopses e legendas no Jellyfin via API.",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="Caminho para arquivo .env (padrão: ./.env)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula as alterações sem modificar nada no servidor.",
    )
    parser.add_argument(
        "--no-metadata",
        action="store_true",
        help="Pula a correção de títulos, capas e sinopses.",
    )
    parser.add_argument(
        "--no-subtitles",
        action="store_true",
        help="Pula a busca e download automático de legendas.",
    )
    parser.add_argument(
        "--no-ads",
        action="store_true",
        help="Pula a exclusão automática de vídeos de propaganda (ex.: BLUDV.mp4).",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Abre a interface gráfica do aplicativo.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Verifica todo o catálogo em vez de apenas itens recentes.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Exibe logs detalhados.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = build_parser().parse_args(argv)
    if args.gui:
        from .gui import launch_gui

        return launch_gui(args.env_file)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    try:
        config = Config.from_env(args.env_file)
    except ValueError as exc:
        print(f"Erro de configuração: {exc}", file=sys.stderr)
        return 1

    client = JellyfinClient(
        base_url=config.jellyfin_url,
        api_key=config.api_key,
        user_id=config.user_id,
    )
    organizer = JellyfinOrganizer(client=client, config=config, dry_run=args.dry_run)
    report = organizer.run(
        fix_metadata=not args.no_metadata,
        fix_subtitles=not args.no_subtitles,
        clean_ads=not args.no_ads,
        recent_only=not args.all,
    )

    print("=== Relatório Jellyfin Auto Organizer ===")
    print(f"Itens verificados : {report.scanned_items}")
    print(f"Propagandas excl. : {len(report.ads_deleted)}")
    for ad in report.ads_deleted:
        print(f"  - {ad}")
    print(f"Movidos p/ Séries : {len(report.episodes_routed)}")
    for routed in report.episodes_routed:
        print(f"  - {routed}")
    print(f"Filmes corrigidos : {len(report.movies_fixed)}")
    for m in report.movies_fixed:
        print(f"  - {m}")
    print(f"Episódios ajustados: {len(report.episodes_fixed)}")
    for e in report.episodes_fixed:
        print(f"  - {e}")
    print(f"Séries corrigidas : {len(report.series_fixed)}")
    for s in report.series_fixed:
        print(f"  - {s}")
    print(f"Legendas baixadas : {len(report.subtitles_downloaded)}")
    for sub in report.subtitles_downloaded:
        print(f"  - {sub}")
    print(f"Coleções atualiz. : {'Sim' if report.collections_refreshed else 'Não'}")
    if report.warnings:
        print(f"Avisos ({len(report.warnings)}):")
        for w in report.warnings:
            print(f"  ! {w}")
    return 0
