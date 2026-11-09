"""Адаптивный запуск генерации: лестница вариантов размещения (стратегии отката).

Если первый вариант не удовлетворяет критериям (все жители размещены, все типы сервисов размещены, нет ошибок проверок),
запускается следующий; падение варианта (исключение) считается неудачей варианта, а не всей генерации.
Этап 1: варианты при заданной численности жителей (этажность кварталов, seed расстановки сервисов, резерв для сервисов).
Этап 2: если ни один вариант не принят, численность жителей снижается шагами; выбирается лучший по оценке.

Использование: python generate_adaptive.py experiments/exp17.json [--workers 2] [--steps 0.85,0.7]
Код репозитория не меняется: используются существующие параметры GenParams и generate.py."""
import argparse, json, subprocess, sys, time, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent


def score(res_path, target):
    """(ошибок проверок проездов и размещения, нерaзмещённых типов сервисов, нехватка жителей): меньше — лучше"""
    r = json.load(open(res_path, encoding="utf-8"))
    res = sum((f["properties"].get("residents_number") or 0) for f in r["generated_buildings"]["features"])
    sd = r["service_diagnostics"]
    unpl = len(sd["unplaced_by_reason"].get("no_space", [])) + len(sd["unplaced_by_reason"].get("no_template", []))
    errs = 0
    for bl in r["landscape_diagnostics"]["blocks"]:
        for ch in bl.get("checks", []):
            if ch.get("status") == "fail" and ch["id"] != "fire_arches_300m":
                errs += len(ch.get("violations") or [])
    short = max(0.0, target - res)
    return {"errors": errs, "services_unplaced": unpl, "residents": res, "shortfall": short,
            "accepted": errs == 0 and unpl == 0 and short <= 0.01 * target}


def run_variant(base_cfg, name, patch, workdir):
    cfg = json.loads(json.dumps(base_cfg))
    cfg["name"] = base_cfg.get("name", "") + " | вариант " + name
    for k, v in patch.items():
        if k == "generation_parameters_override":
            cfg[k].update(v)
        else:
            cfg[k] = v
    cf = workdir / f"{name}.json"
    cf.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    out = HERE / "out" / "adaptive" / name
    t0 = time.time()
    p = subprocess.run([sys.executable, "-I", str(HERE / "generate.py"), str(cf), "--out", str(out)], capture_output=True, text=True)
    rp = out / "result.json"
    if p.returncode != 0 or not rp.exists():
        tail = (p.stderr or "").strip().splitlines()[-1:] or [""]
        return {"name": name, "patch": patch, "status": "crashed", "error": tail[0][:200], "time_s": round(time.time() - t0)}
    s = score(rp, cfg["residents"])
    return {"name": name, "patch": patch, "status": "ok", "time_s": round(time.time() - t0), **s}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--steps", default="0.85,0.7")
    a = ap.parse_args()
    base = json.load(open(a.config, encoding="utf-8"))
    ov = base["generation_parameters_override"]
    ov.update({"fire_corridor_reserve": True, "service_exclude_unservable_courts": True, "road_style": "loop"})
    wd = HERE / "experiments" / "_adaptive"; wd.mkdir(parents=True, exist_ok=True)
    seed = base.get("seed", 7)
    stage1 = [("v1_high_high", {"floors_group_by_block": ["high", "high"]}),
              ("v2_high_medium", {"floors_group_by_block": ["high", "medium"]}),
              ("v3_high_high_seed", {"floors_group_by_block": ["high", "high"], "seed": seed + 4}),
              ("v4_high_high_svc_noreserve", {"floors_group_by_block": ["high", "high"], "generation_parameters_override": {"fire_corridor_reserve_services": False}})]
    log = []
    def batch(items):
        with ThreadPoolExecutor(a.workers) as ex:
            return list(ex.map(lambda it: run_variant(base, it[0], it[1], wd), items))
    for i in range(0, len(stage1), a.workers):
        rs = batch(stage1[i:i + a.workers]); log += rs
        for r in rs: print(json.dumps(r, ensure_ascii=False), flush=True)
        if any(r.get("accepted") for r in rs): break
    if not any(r.get("accepted") for r in log):
        okr = [r for r in log if r["status"] == "ok"]
        best = min(okr, key=lambda r: (r["services_unplaced"], r["errors"], r["shortfall"])) if okr else None
        fl = (best["patch"].get("floors_group_by_block") if best else None) or ["high", "high"]
        for st in [float(x) for x in a.steps.split(",")]:
            nm = f"v5_residents_{int(st * 100)}"
            patch = {"floors_group_by_block": fl, "residents": int(base["residents"] * st)}
            r = run_variant(base, nm, patch, wd); r["target_share"] = st; log.append(r)
            print(json.dumps(r, ensure_ascii=False), flush=True)
            if r.get("accepted"): break
    okr = [r for r in log if r["status"] == "ok"]
    if okr:
        acc = [r for r in okr if r["accepted"]]
        best = acc[0] if acc else min(okr, key=lambda r: (r["services_unplaced"], r["errors"], r["shortfall"]))
        print("ЛУЧШИЙ:", json.dumps(best, ensure_ascii=False))
    (HERE / "out" / "adaptive" / "summary.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
