"""Plan locally by default; --preview renders only the first 20 seconds."""
import argparse
import json
from pathlib import Path

from app.campaigns.jacob_soul_bastidores import build_plan, load_campaign

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAMPAIGN = ROOT / "campaigns/jacob-soul-bastidores/campaign.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, default=DEFAULT_CAMPAIGN)
    parser.add_argument("--preview", action="store_true", help="render local de apenas 20 segundos")
    args = parser.parse_args(argv)
    try:
        plan = build_plan(load_campaign(args.campaign), ROOT)
    except (ValueError, OSError) as exc:
        print(f"MANIFESTO INVÁLIDO: {exc}")
        return 2
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if args.preview:
        from app.campaigns.jacob_soul_local import render_preview
        try:
            output = render_preview(load_campaign(args.campaign), ROOT)
        except (ValueError, OSError, RuntimeError) as exc:
            print(f"PREVIEW RECUSADO: {exc}")
            return 2
        print(f"PREVIEW LOCAL: {output} — custo pago R$ 0,00")
        return 0
    print("DRY-RUN: sem rede, Redis, providers ou vídeo. Custo pago R$ 0,00.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
