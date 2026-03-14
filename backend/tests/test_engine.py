from app.models.enums import MatchResult, Player
from app.models.game import BOARD_SIZE, GameState, Piece, Position
from app.services.engine import CheckersEngine


def empty_state(current_player: Player = Player.WHITE) -> GameState:
    return GameState(
        board=[[None for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)],
        current_player=current_player,
    )


def test_initial_board_has_12_pieces_per_side() -> None:
    state = GameState.initial()

    counts = state.piece_counts()

    assert counts['whitePawns'] == 12
    assert counts['blackPawns'] == 12
    assert counts['whiteKings'] == 0
    assert counts['blackKings'] == 0


def test_simple_moves_for_regular_piece_remain_forward_only() -> None:
    engine = CheckersEngine()
    state = empty_state(Player.WHITE)
    state.board[5][2] = Piece(player=Player.WHITE)

    moves = engine.get_legal_moves(state)
    destinations = {(move.end.row, move.end.col) for move in moves}

    assert destinations == {(4, 1), (4, 3)}


def test_regular_piece_can_capture_backward_on_diagonal() -> None:
    engine = CheckersEngine()
    state = empty_state(Player.WHITE)
    state.board[4][3] = Piece(player=Player.WHITE)
    state.board[5][4] = Piece(player=Player.BLACK)

    moves = engine.get_legal_moves(state)

    assert len(moves) == 1
    move = moves[0]
    assert move.is_capture is True
    assert move.start == Position(4, 3)
    assert move.end == Position(6, 5)
    assert move.captures == (Position(5, 4),)


def test_capture_priority_hides_simple_moves() -> None:
    engine = CheckersEngine()
    state = empty_state(Player.WHITE)
    state.board[4][3] = Piece(player=Player.WHITE)
    state.board[5][4] = Piece(player=Player.BLACK)

    moves = engine.get_legal_moves(state)

    assert moves
    assert all(move.is_capture for move in moves)


def test_apply_move_removes_captured_piece_and_switches_turn() -> None:
    engine = CheckersEngine()
    state = empty_state(Player.WHITE)
    state.board[4][3] = Piece(player=Player.WHITE)
    state.board[5][4] = Piece(player=Player.BLACK)
    move = engine.get_legal_moves(state)[0]

    applied = engine.apply_move(state, move)

    assert applied.state.board[4][3] is None
    assert applied.state.board[5][4] is None
    assert applied.state.board[6][5] == Piece(player=Player.WHITE)
    assert applied.state.current_player == Player.BLACK


def test_piece_is_promoted_on_last_row() -> None:
    engine = CheckersEngine()
    state = empty_state(Player.WHITE)
    state.board[1][2] = Piece(player=Player.WHITE)

    move = next(move for move in engine.get_legal_moves(state) if move.end == Position(0, 1))
    applied = engine.apply_move(state, move)

    assert applied.promoted is True
    assert applied.state.board[0][1] == Piece(player=Player.WHITE, king=True)


def test_game_result_is_win_when_opponent_has_no_pieces() -> None:
    engine = CheckersEngine()
    state = empty_state(Player.WHITE)
    state.board[2][1] = Piece(player=Player.WHITE)
    move = next(iter(engine.get_legal_moves(state)))

    applied = engine.apply_move(state, move)

    assert applied.state.winner == MatchResult.WHITE_WIN
