# ai_player.py
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
import time

from engine import GameState, legal_moves, apply_move, is_terminal, final_result


@dataclass
class SearchStats:
    generated_nodes: int = 0     # cik virsotnes izveidotas (koka mezgli)
    evaluated_nodes: int = 0     # cik virsotnes novērtētas ar heuristiku/terminālo vērtību
    total_ai_time: float = 0.0   # kopējais AI laiks sekundēs
    ai_moves: int = 0            # cik AI gājieni veikti

    def reset(self) -> None:
        self.generated_nodes = 0
        self.evaluated_nodes = 0
        self.total_ai_time = 0.0
        self.ai_moves = 0

    @property
    def avg_ai_move_time(self) -> float:
        return self.total_ai_time / self.ai_moves if self.ai_moves else 0.0


@dataclass
class Node:
    state: GameState
    move: Optional[int] = None              # gājiens, kas atveda uz šo stāvokli
    depth: int = 0
    children: List["Node"] = field(default_factory=list)
    value: Optional[float] = None           # novērtējums (heuristika vai minimax rezultāts)


def heuristic(state: GameState) -> float:
    """
    Heiristiska novērtēšana depth-limit gadījumā.
    Ideja: spēles gala uzvara balstās uz gala punktu paritāti, bet lokāli izmantojam
    score + bank ar mazu svaru + mobilitāti (cik gājienu).
    """
    moves = legal_moves(state)
    mobility = len(moves)

    # bankai dodam mazāku svaru, jo tā ietekmē tikai beigās
    return (state.score * 1.0) + (state.bank * 0.25) + (mobility * 0.1)


def terminal_utility_for_ai(state: GameState) -> float:
    """
    Terminālais novērtējums AI perspektīvā:
    +1 AI uzvara, -1 AI zaudē.
    """
    r = final_result(state)
    return 1.0 if r["winner_is_ai"] else -1.0


def build_tree(root_state: GameState, depth: int, stats: Optional[SearchStats] = None) -> Node:
    """
    Ģenerē spēles koku līdz dotajam dziļumam un glabā kā Node struktūru.
    """
    if stats is None:
        stats = SearchStats()

    def _build(state: GameState, d: int, current_depth: int) -> Node:
        node = Node(state=state, move=None, depth=current_depth)
        stats.generated_nodes += 1

        if d == 0 or is_terminal(state):
            return node

        for m in legal_moves(state):
            child_state = apply_move(state, m)
            child = Node(state=child_state, move=m, depth=current_depth + 1)
            stats.generated_nodes += 1
            child = _build(child_state, d - 1, current_depth + 1)
            child.move = m
            node.children.append(child)

        return node

    return _build(root_state, depth, 0)


def minimax_on_tree(node: Node, depth: int, maximizing_ai: bool, stats: SearchStats) -> float:
    """
    Minimax pārlūkošana uz priekšu n-gājieniem pār UZBŪVĒTA KOKA.
    """
    state = node.state
    if depth == 0 or is_terminal(state) or not node.children:
        stats.evaluated_nodes += 1
        # ja patiešām termināls, dodam “pareizu” utilitāti, citādi heuristiku
        if is_terminal(state):
            return terminal_utility_for_ai(state)
        return heuristic(state)

    if maximizing_ai:
        best = float("-inf")
        for ch in node.children:
            val = minimax_on_tree(ch, depth - 1, False, stats)
            best = max(best, val)
        node.value = best
        return best
    else:
        best = float("inf")
        for ch in node.children:
            val = minimax_on_tree(ch, depth - 1, True, stats)
            best = min(best, val)
        node.value = best
        return best


def alphabeta_on_tree(node: Node, depth: int, alpha: float, beta: float, maximizing_ai: bool, stats: SearchStats) -> float:
    """
    Alpha-beta pārlūkošana uz priekšu n-gājieniem pār UZBŪVĒTA KOKA.
    """
    state = node.state
    if depth == 0 or is_terminal(state) or not node.children:
        stats.evaluated_nodes += 1
        if is_terminal(state):
            return terminal_utility_for_ai(state)
        return heuristic(state)

    if maximizing_ai:
        value = float("-inf")
        for ch in node.children:
            value = max(value, alphabeta_on_tree(ch, depth - 1, alpha, beta, False, stats))
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        node.value = value
        return value
    else:
        value = float("inf")
        for ch in node.children:
            value = min(value, alphabeta_on_tree(ch, depth - 1, alpha, beta, True, stats))
            beta = min(beta, value)
            if alpha >= beta:
                break
        node.value = value
        return value


def choose_move(state: GameState, algorithm: str = "alphabeta", depth: int = 6, stats: Optional[SearchStats] = None) -> int:
    """
    Atgriež AI gājienu. Obligāti: minimax + alpha-beta izvēle.
    Obligāti: koka ģenerēšana + heuristika + n-gājieni.
    """
    if stats is None:
        stats = SearchStats()

    moves = legal_moves(state)
    if not moves:
        raise ValueError("No legal moves available.")

    t0 = time.perf_counter()

    # ģenerē koku līdz dziļumam
    root = build_tree(state, depth, stats=stats)

    # AI vienmēr ir “maximizing” spēlētājs (mēs vērtējam AI uzvaru)
    if algorithm.lower() == "minimax":
        minimax_on_tree(root, depth, maximizing_ai=True, stats=stats)
    elif algorithm.lower() in ("alphabeta", "alpha-beta", "alpha_beta"):
        alphabeta_on_tree(root, depth, alpha=float("-inf"), beta=float("inf"), maximizing_ai=True, stats=stats)
    else:
        raise ValueError("Unknown algorithm. Use 'minimax' or 'alphabeta'.")

    # izvēlamies labāko bērnu pēc value
    best_move = None
    best_val = float("-inf")
    for ch in root.children:
        # katram bērnam value var būt iestatīts rekursijas laikā, bet drošībai:
        val = ch.value if ch.value is not None else heuristic(ch.state)
        if val > best_val:
            best_val = val
            best_move = ch.move

    if best_move is None:
        best_move = moves[0]

    t1 = time.perf_counter()
    stats.total_ai_time += (t1 - t0)
    stats.ai_moves += 1

    return int(best_move)