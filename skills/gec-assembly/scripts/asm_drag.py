# -*- coding: utf-8 -*-
"""
gec-assembly: «тяни манипулятор мышью». Расчёт отделён от интерфейса, чтобы проверяться в самотесте.
ВАЖНО: позу менять только из операторов (modal/execute), НИКОГДА из обработчиков depsgraph_update -
view_layer.update() внутри них роняет Blender (EXCEPTION_ACCESS_VIOLATION, 03.12.2026).
"""
import numpy as np
import asm

def free_joints(start):
    """оси от начальной до конца свободны, всё до неё заморожено"""
    return asm.JOINTS[asm.JOINTS.index(start):]

def drag_reach(rig, q_start, q_now, start, delta, keep_tilt=False, iters=12):
    """конец манипулятора идёт за курсором: цель = положение конца в начале протяжки + delta (мм, мировые)"""
    T = np.array(rig.ee(q_start)); T[:3, 3] += np.array(delta, float)
    fixed = [j for j in asm.JOINTS if j not in free_joints(start)]
    q, pe, ae, ok = rig.ik(T, q0=q_now, fixed=fixed, pos_only=not keep_tilt, iters=iters, w_rot=20.0)
    for j in asm.JOINTS:
        lo, hi = rig.lim[j]; q[j] = q_now[j] if j in fixed else min(hi, max(lo, q[j]))
    return q, pe

def drag_one(rig, q_start, joint, dx_px, gain=0.35):
    """крутить только одну ось: движение мыши по горизонтали, с пределами"""
    q = dict(q_start); lo, hi = rig.lim[joint]; q[joint] = min(hi, max(lo, q_start[joint] + dx_px * gain)); return q
