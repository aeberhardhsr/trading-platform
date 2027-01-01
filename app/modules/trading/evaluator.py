"""A fixed strategy registry runs in a bounded subprocess shared by consecutive calls."""

import multiprocessing
import threading

from app.core.db import Problem
from app.core.domain import target

local = threading.local()


def _loop(pipe, evaluate):
    while True:
        try:
            args = pipe.recv()
        except EOFError:
            return
        try:
            pipe.send((True, evaluate(*args)))
        except Exception as exc:
            pipe.send((False, type(exc).__name__))


def bounded(*args, timeout=1.5, evaluate=target):
    worker = getattr(local, "worker", None)
    if not worker or not worker.is_alive() or local.evaluate != evaluate:
        if worker and worker.is_alive():
            worker.kill()
            worker.join()
        ctx = multiprocessing.get_context("spawn")
        local.pipe, child = ctx.Pipe()
        worker = ctx.Process(target=_loop, args=(child, evaluate), daemon=True)
        worker.start()
        child.close()
        local.worker = worker
        local.evaluate = evaluate
    try:
        local.pipe.send(args)
        if not local.pipe.poll(timeout):
            worker.kill()
            worker.join()
            raise Problem("Strategie-Zeitlimit")
        valid, result = local.pipe.recv()
        if not valid:
            raise Problem(result)
        return result
    except (BrokenPipeError, EOFError, OSError) as exc:
        raise Problem("Strategieprozess unterbrochen") from exc
