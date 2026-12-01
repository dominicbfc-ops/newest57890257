import os
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

GAME_BOARD = [
    ['r', 'n', 'b', 'q', 'k', 'b', 'n', 'r'],
    ['p', 'p', 'p', 'p', 'p', 'p', 'p', 'p'],
    ['.', '.', '.', '.', '.', '.', '.', '.'],
    ['.', '.', '.', '.', '.', '.', '.', '.'],
    ['.', '.', '.', '.', '.', '.', '.', '.'],
    ['.', '.', '.', '.', '.', '.', '.', '.'],
    ['P', 'P', 'P', 'P', 'P', 'P', 'P', 'P'],
    ['R', 'N', 'B', 'Q', 'K', 'B', 'N', 'R'],
]

PIECE_GLYPHS = {
    'P': '♙', 'R': '♖', 'N': '♘', 'B': '♗', 'Q': '♕', 'K': '♔',
    'p': '♟', 'r': '♜', 'n': '♞', 'b': '♝', 'q': '♛', 'k': '♚',
    '.': '',
}

BOT_TIME_CONTROLS = (1, 3, 10)


def _square_style(is_light, theme='classic'):
    if theme == 'wood':
        return "background-color: #806344;" if not is_light else "background-color: #ead9b5;"

    if theme == 'night':
        return "background-color: #36545b;" if not is_light else "background-color: #d3e2dd;"

    if theme == 'ocean':
        return "background-color: #075985;" if not is_light else "background-color: #bae6fd;"

    if theme == 'neon':
        return "background-color: #4c1d95;" if not is_light else "background-color: #d8b4fe;"

    if theme == 'marble':
        return "background-color: #475569;" if not is_light else "background-color: #f1f5f9;"

    if theme == 'desert':
        return "background-color: #a16207;" if not is_light else "background-color: #fef3c7;"

    if theme == 'forest':
        return "background-color: #166534;" if not is_light else "background-color: #dcfce7;"

    if theme == 'rose':
        return "background-color: #9d174d;" if not is_light else "background-color: #fce7f3;"

    if theme == 'ice':
        return "background-color: #1e3a8a;" if not is_light else "background-color: #e0f2fe;"

    return "background-color: #66836b;" if not is_light else "background-color: #eee9d8;"


def render_html_board(theme='classic'):
    grid_html = ""
    files = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h']
    for r_idx, row in enumerate(GAME_BOARD):
        rank = 8 - r_idx
        for c_idx, piece_char in enumerate(row):
            coord = f"{files[c_idx]}{rank}"
            is_light = (r_idx + c_idx) % 2 == 0
            bg_style = _square_style(is_light, theme)

            glyph = PIECE_GLYPHS.get(piece_char, '')
            if glyph:
                piece_class = 'piece piece-white' if piece_char.isupper() else 'piece piece-black'
                piece_element = f'<span class="{piece_class}" data-piece="{piece_char}" draggable="true" aria-label="{piece_char}">{glyph}</span>'
            else:
                piece_element = ''

            grid_html += f"""
            <div class="square {'light-square' if is_light else 'dark-square'}"
                 id="square-{coord}"
                 data-coord="{coord}"
                 data-row="{r_idx}"
                 data-col="{c_idx}"
                 style="{bg_style}">
                <span class="coord-label">{coord}</span>
                {piece_element}
            </div>
            """
    return grid_html


def get_web_page(theme='classic'):
    return f"""HTTP/1.1 bs200 OK\r\nContent-Type: text/html\r\n\r\n
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            * {{ box-sizing: border-box; }}
            body {{ background: radial-gradient(ellipse at 18% 12%, rgba(35, 91, 73, 0.3), transparent 35%), radial-gradient(ellipse at 88% 85%, rgba(108, 78, 40, 0.18), transparent 34%), #111916; color: #edf4ef; display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; padding: clamp(16px, 3vw, 42px); font-family: "Segoe UI", Arial, sans-serif; }}
            .game-wrap {{ width: min(1320px, 100%); display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.72fr); grid-template-areas: "board controls"; align-items: center; justify-items: center; gap: clamp(24px, 5vw, 72px); }}
            .hud {{ grid-area: controls; width: min(100%, 410px); display: flex; flex-direction: column; align-items: stretch; gap: 16px; padding: clamp(20px, 3vw, 34px); color: #edf4ef; background: linear-gradient(150deg, rgba(33, 47, 40, 0.96), rgba(24, 34, 30, 0.97)); border: 1px solid rgba(187, 211, 194, 0.13); border-radius: 24px; box-shadow: 0 24px 70px rgba(0, 0, 0, 0.34), inset 0 1px rgba(255,255,255,0.04); }}
            .game-heading {{ padding-bottom: 4px; }}
            .game-heading .eyebrow {{ color: #9dc5a8; font-size: 11px; font-weight: 800; letter-spacing: 0.18em; }}
            .game-heading h1 {{ margin: 8px 0 4px; color: #f3f7f3; font-size: clamp(30px, 4vw, 42px); line-height: 1.05; letter-spacing: -0.045em; }}
            .game-heading h1 span {{ color: #a7d6b3; }}
            .game-heading p {{ margin: 0; color: #aab8af; font-size: 14px; }}
            .status {{ min-height: 46px; display: flex; align-items: center; padding: 11px 14px; color: #e8f4eb; background: rgba(11, 19, 15, 0.62); border: 1px solid rgba(169, 207, 177, 0.14); border-radius: 12px; font-size: 15px; font-weight: 700; }}
            #clock-display {{ color: #f0d99a; font-variant-numeric: tabular-nums; justify-content: center; }}
            .difficulty-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }}
            .theme-row {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; color: #c4d1c8; font-size: 13px; font-weight: 600; }}
            .theme-select {{ min-width: 0; padding: 10px 12px; border: 1px solid #405249; border-radius: 10px; background: #17231d; color: #f3f4f6; font: inherit; }}
            .theme-row .theme-select {{ width: min(62%, 220px); }}
            .account-row {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; justify-content: flex-start; padding: 12px; background: rgba(12, 21, 16, 0.55); border: 1px solid rgba(169, 207, 177, 0.12); border-radius: 14px; color: #cbd6ce; font-size: 13px; }}
            .account-row strong {{ color: #f2f7f3; }}
            .account-row span {{ padding: 5px 8px; color: #a9d8b5; background: rgba(84, 138, 98, 0.15); border-radius: 7px; }}
            .account-row form {{ margin: 0; }}
            .game-actions {{ display: flex; align-items: center; justify-content: flex-start; flex-wrap: wrap; gap: 8px; width: 100%; }}
            #clock-display[hidden] {{ display: none; }}
            .difficulty-btn {{ min-width: 0; padding: 10px 12px; border: 1px solid #3b4b42; border-radius: 10px; cursor: pointer; background: #25332b; color: #d7e1d9; font: inherit; font-size: 13px; font-weight: 700; transition: background 0.18s ease, transform 0.18s ease, border-color 0.18s ease; }}
            .difficulty-btn:hover {{ transform: translateY(-1px); border-color: #7da98a; }}
            .difficulty-btn.active {{ background: #a9d6b2; border-color: #a9d6b2; color: #14251a; box-shadow: 0 5px 18px rgba(112, 174, 127, 0.2); }}
            .reset-btn {{ padding: 10px 14px; border: 1px solid #405249; border-radius: 10px; cursor: pointer; background: #25332b; color: #edf4ef; font: inherit; font-size: 13px; font-weight: 700; transition: background 0.18s ease, transform 0.18s ease, border-color 0.18s ease; }}
            .reset-btn:hover {{ transform: translateY(-1px); border-color: #82a88b; background: #304337; }}
            #reset-game {{ width: 100%; padding: 13px 16px; border-color: #a9d6b2; background: #a9d6b2; color: #14251a; font-size: 14px; }}
            #reset-game:hover {{ background: #bee6c5; }}
            #resign-game {{ color: #f2b1a9; }}
            button:focus-visible, select:focus-visible, input:focus-visible {{ outline: 3px solid #a9d6b2; outline-offset: 3px; }}
            .chessboard {{ grid-area: board; display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); grid-template-rows: repeat(8, minmax(0, 1fr)); width: min(58vw, 78vh, 720px); max-width: 100%; aspect-ratio: 1; padding: 8px; border: 1px solid rgba(224, 209, 174, 0.32); border-radius: 18px; background: linear-gradient(145deg, #5c4935, #312c24); box-shadow: 0 30px 80px rgba(0,0,0,0.44), 0 0 0 8px rgba(255,255,255,0.025); overflow: hidden; }}
            .square {{ position: relative; display: flex; justify-content: center; align-items: center; cursor: pointer; overflow: hidden; transition: box-shadow 0.15s ease; }}
            .square.valid-drop {{ box-shadow: inset 0 0 0 5px #f4d35e; }}
            .square.selected {{ box-shadow: inset 0 0 0 5px #38bdf8; }}
            .piece {{ position: relative; z-index: 1; font-size: 64px; line-height: 1; pointer-events: auto; user-select: none; cursor: grab; filter: drop-shadow(0 3px 3px rgba(0,0,0,0.55)); }}
            .piece:active {{ cursor: grabbing; }}
            .piece-white {{ color: #fff7df; -webkit-text-stroke: 1.7px #183128; text-shadow: 0 2px 3px rgba(12,24,18,0.95), 0 0 5px rgba(255,247,223,0.55); }}
            .piece-black {{ color: #17231d; -webkit-text-stroke: 2px #ffd166; text-shadow: 1px 0 #ffd166, -1px 0 #ffd166, 0 1px #ffd166, 0 -1px #ffd166, 0 0 6px rgba(255,209,102,0.85); }}
            body.piece-style-classic .piece-white {{ color: #fff7df; -webkit-text-stroke: 1.7px #183128; text-shadow: 0 2px 3px rgba(12,24,18,0.95), 0 0 5px rgba(255,247,223,0.55); }}
            body.piece-style-classic .piece-black {{ color: #17231d; -webkit-text-stroke: 2px #ffd166; text-shadow: 1px 0 #ffd166, -1px 0 #ffd166, 0 1px #ffd166, 0 -1px #ffd166, 0 0 6px rgba(255,209,102,0.85); }}
            body.piece-style-ivory .piece-white {{ color: #fffdf5; -webkit-text-stroke: 1px #8b7355; text-shadow: 0 2px 3px #241b14; }}
            body.piece-style-ivory .piece-black {{ color: #3b3028; -webkit-text-stroke: 1px #e6d5b8; text-shadow: 0 2px 4px #000; }}
            body.piece-style-bronze .piece-white {{ color: #f5c27a; -webkit-text-stroke: 1px #704214; text-shadow: 0 0 8px #d97706; }}
            body.piece-style-bronze .piece-black {{ color: #78350f; -webkit-text-stroke: 1.5px #fbbf24; text-shadow: 0 0 8px #92400e; }}
            body.piece-style-neon .piece-white {{ color: #67e8f9; -webkit-text-stroke: 1px #164e63; text-shadow: 0 0 6px #22d3ee, 0 0 14px #06b6d4; }}
            body.piece-style-neon .piece-black {{ color: #f0abfc; -webkit-text-stroke: 1px #701a75; text-shadow: 0 0 6px #e879f9, 0 0 14px #c026d3; }}
            body.piece-style-ruby .piece-white {{ color: #ffe4e6; -webkit-text-stroke: 1.5px #9f1239; text-shadow: 0 2px 4px #4c0519; }}
            body.piece-style-ruby .piece-black {{ color: #be123c; -webkit-text-stroke: 1.5px #fecdd3; text-shadow: 0 0 7px #fb7185; }}
            body.piece-style-sapphire .piece-white {{ color: #dbeafe; -webkit-text-stroke: 1.5px #1e3a8a; text-shadow: 0 0 7px #60a5fa; }}
            body.piece-style-sapphire .piece-black {{ color: #1d4ed8; -webkit-text-stroke: 1.5px #bfdbfe; text-shadow: 0 0 7px #3b82f6; }}
            body.piece-style-emerald .piece-white {{ color: #d1fae5; -webkit-text-stroke: 1.5px #065f46; text-shadow: 0 0 7px #34d399; }}
            body.piece-style-emerald .piece-black {{ color: #047857; -webkit-text-stroke: 1.5px #a7f3d0; text-shadow: 0 0 7px #10b981; }}
            body.piece-style-monochrome .piece-white {{ color: #fff; -webkit-text-stroke: 1px #111; text-shadow: 0 2px 3px #000; }}
            body.piece-style-monochrome .piece-black {{ color: #111; -webkit-text-stroke: 1px #fff; text-shadow: 0 1px 3px #fff; }}
            body.piece-style-outline .piece-white {{ color: transparent; -webkit-text-stroke: 2px #fff; text-shadow: 0 0 5px #fff; }}
            body.piece-style-outline .piece-black {{ color: transparent; -webkit-text-stroke: 2px #111; text-shadow: 0 0 5px #facc15; }}
            body.piece-style-arcade .piece-white {{ color: #fef08a; -webkit-text-stroke: 1.5px #713f12; text-shadow: 3px 3px 0 #ea580c, 0 0 8px #fde047; }}
            body.piece-style-arcade .piece-black {{ color: #a3e635; -webkit-text-stroke: 1.5px #365314; text-shadow: 3px 3px 0 #166534, 0 0 8px #84cc16; }}
            .coord-label {{ position: absolute; z-index: 2; bottom: 3px; right: 5px; font-size: 11px; font-weight: 700; color: rgba(20,30,24,0.8); font-family: monospace; pointer-events: none; }}
            .dark-square .coord-label {{ color: rgba(255,255,255,0.82); }}
            @media (max-width: 900px) {{
                body {{ align-items: flex-start; }}
                .game-wrap {{ max-width: 720px; grid-template-columns: minmax(0, 1fr); grid-template-areas: "board" "controls"; gap: 24px; }}
                .hud {{ width: min(100%, 640px); }}
                .chessboard {{ width: min(84vw, 68vh, 640px); }}
            }}
            @media (max-width: 600px) {{
                body {{ padding: 14px 12px 24px; }}
                .game-wrap {{ gap: 18px; }}
                .hud {{ gap: 13px; padding: 18px; border-radius: 18px; }}
                .chessboard {{ width: min(94vw, 62vh); padding: 5px; border-radius: 12px; }}
                .piece {{ font-size: 48px; }}
                .theme-row {{ align-items: flex-start; }}
                .theme-row .theme-select {{ width: 60%; }}
                .account-row {{ gap: 7px; }}
            }}
        </style>
    </head>
    <body>
        <div class="game-wrap">
            <div class="hud">
                <header class="game-heading">
                    <span class="eyebrow">THINK AHEAD · PLAY BOLD</span>
                    <h1>Chess <span>vs Bot</span></h1>
                    <p>Make your move. Own the board.</p>
                </header>
                <div class="game-actions">
                    <button id="offer-draw" class="reset-btn" type="button">Offer draw</button>
                    <button id="resign-game" class="reset-btn" type="button">Resign</button>
                </div>
                <label class="theme-row" for="board-theme">Board style
                    <select id="board-theme" class="theme-select">
                        <option value="classic">Classic</option>
                        <option value="wood">Wood</option>
                        <option value="night">Night</option>
                        <option value="ocean">Ocean</option>
                        <option value="neon">Neon</option>
                        <option value="marble">Marble</option>
                        <option value="desert">Desert</option>
                        <option value="forest">Forest</option>
                        <option value="rose">Rose</option>
                        <option value="ice">Ice</option>
                    </select>
                </label>
                <label class="theme-row" for="piece-style">Piece style
                    <select id="piece-style" class="theme-select">
                        <option value="classic">Classic</option>
                        <option value="ivory">Ivory &amp; Onyx</option>
                        <option value="bronze">Bronze</option>
                        <option value="neon">Neon</option>
                        <option value="ruby">Ruby</option>
                        <option value="sapphire">Sapphire</option>
                        <option value="emerald">Emerald</option>
                        <option value="monochrome">Monochrome</option>
                        <option value="outline">Outline</option>
                        <option value="arcade">Arcade</option>
                    </select>
                </label>
                <div id="status" class="status">White to move</div>
                <label class="theme-row" for="bot-time-control">Bot time control
                    <select id="bot-time-control" class="theme-select">
                        <option value="0" selected>Untimed</option>
                        <option value="1">1 minute</option>
                        <option value="3">3 minutes</option>
                        <option value="10">10 minutes</option>
                    </select>
                </label>
                <div id="clock-display" class="status" aria-live="polite"></div>
                <div class="difficulty-row">
                    <button class="difficulty-btn active" data-difficulty="easy">Easy</button>
                    <button class="difficulty-btn" data-difficulty="medium">Medium</button>
                    <button class="difficulty-btn" data-difficulty="hard">Hard</button>
                </div>
                <button id="reset-game" class="reset-btn" type="button">New Game</button>
            </div>
            <div class="chessboard">{render_html_board(theme)}</div>
        </div>

        <script>
            const boardSquares = Array.from(document.querySelectorAll('.square'));
            const statusBox = document.getElementById('status');
            const themeSelect = document.getElementById('board-theme');
            const pieceStyleSelect = document.getElementById('piece-style');
            const gameMode = 'bot';
            const botTimeControlSelect = document.getElementById('bot-time-control');
            const clockDisplay = document.getElementById('clock-display');
            let dragState = null;
            let selectedSquare = null;
            let currentTurn = 'white';
            let moveLock = false;
            let selectedTimeControl = localStorage.getItem('chessBotTimeControl') || '0';
            let gameStarted = false;
            let gameEnded = false;
            let remainingClockMs = {{ white: 0, black: 0 }};
            let clockInterval = null;
            let clockLastUpdatedAt = Date.now();
            let botDifficulty = sessionStorage.getItem('chessBotDifficulty') || 'easy';
            let lastMove = null;
            let castlingRights = {{ whiteKingSide: true, whiteQueenSide: true, blackKingSide: true, blackQueenSide: true }};

            function applyBoardTheme(theme) {{
                const colors = {{
                    classic: ['#eee9d8', '#66836b'],
                    wood: ['#ead9b5', '#806344'],
                    night: ['#d3e2dd', '#36545b'],
                    ocean: ['#bae6fd', '#075985'],
                    neon: ['#d8b4fe', '#4c1d95'],
                    marble: ['#f1f5f9', '#475569'],
                    desert: ['#fef3c7', '#a16207'],
                    forest: ['#dcfce7', '#166534'],
                    rose: ['#fce7f3', '#9d174d'],
                    ice: ['#e0f2fe', '#1e3a8a']
                }};
                const palette = Object.hasOwn(colors, theme) ? colors[theme] : colors.classic;
                boardSquares.forEach((square) => {{
                    const isLight = square.classList.contains('light-square');
                    square.style.backgroundColor = palette[isLight ? 0 : 1];
                }});
                themeSelect.value = Object.hasOwn(colors, theme) ? theme : 'classic';
                localStorage.setItem('chessBoardTheme', themeSelect.value);
            }}

            themeSelect.addEventListener('change', () => applyBoardTheme(themeSelect.value));
            applyBoardTheme(localStorage.getItem('chessBoardTheme') || '{theme}');

            function applyPieceStyle(style) {{
                const styles = ['classic', 'ivory', 'bronze', 'neon', 'ruby', 'sapphire', 'emerald', 'monochrome', 'outline', 'arcade'];
                const selectedStyle = styles.includes(style) ? style : 'classic';
                document.body.classList.remove(...styles.map((name) => `piece-style-${{name}}`));
                document.body.classList.add(`piece-style-${{selectedStyle}}`);
                pieceStyleSelect.value = selectedStyle;
                localStorage.setItem('chessPieceStyle', selectedStyle);
            }}

            pieceStyleSelect.addEventListener('change', () => applyPieceStyle(pieceStyleSelect.value));
            applyPieceStyle(localStorage.getItem('chessPieceStyle') || 'classic');

            const PIECE_VALUES = {{
                'p': 100, 'n': 320, 'b': 330, 'r': 500, 'q': 900, 'k': 20000,
                'P': 100, 'N': 320, 'B': 330, 'R': 500, 'Q': 900, 'K': 20000
            }};

            function pickSquareId(row, col) {{
                return `#square-${{String.fromCharCode(97 + col)}}${{8 - row}}`;
            }}

            function pieceColor(piece) {{
                if (!piece || piece === '.') return null;
                return piece === piece.toUpperCase() ? 'white' : 'black';
            }}

            function cloneBoard(board) {{
                return board.map((row) => [...row]);
            }}

            function getBoardState() {{
                const board = Array.from({{ length: 8 }}, () => Array(8).fill('.'));
                boardSquares.forEach((square) => {{
                    const piece = square.querySelector('.piece');
                    if (!piece) return;
                    const row = Number(square.dataset.row);
                    const col = Number(square.dataset.col);
                    board[row][col] = piece.dataset.piece;
                }});
                return board;
            }}

            function isFriendly(piece, targetPiece) {{
                if (!piece || !targetPiece || targetPiece === '.') return false;
                return pieceColor(piece) === pieceColor(targetPiece);
            }}

            function findKing(board, color) {{
                const target = color === 'white' ? 'K' : 'k';
                for (let r = 0; r < 8; r++) {{
                    for (let c = 0; c < 8; c++) {{
                        if (board[r][c] === target) return {{ row: r, col: c }};
                    }}
                }}
                return null;
            }}

            function isSquareAttacked(board, row, col, byColor) {{
                const pawnRow = row + (byColor === 'white' ? 1 : -1);
                const pawn = byColor === 'white' ? 'P' : 'p';
                for (const direction of [-1, 1]) {{
                    const c = col + direction;
                    if (pawnRow >= 0 && pawnRow < 8 && c >= 0 && c < 8 && board[pawnRow][c] === pawn) return true;
                }}

                const knightOffsets = [[2,1],[2,-1],[-2,1],[-2,-1],[1,2],[1,-2],[-1,2],[-1,-2]];
                for (const [dr, dc] of knightOffsets) {{
                    const r = row + dr;
                    const c = col + dc;
                    const piece = byColor === 'white' ? 'N' : 'n';
                    if (r >= 0 && r < 8 && c >= 0 && c < 8 && board[r][c] === piece) return true;
                }}

                for (const [dr, dc] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]]) {{
                    let r = row + dr;
                    let c = col + dc;
                    while (r >= 0 && r < 8 && c >= 0 && c < 8) {{
                        const target = board[r][c];
                        if (target === '.') {{
                            r += dr;
                            c += dc;
                            continue;
                        }}
                        const sameColorPiece = pieceColor(target) === byColor;
                        if (sameColorPiece) {{
                            const upper = target.toUpperCase();
                            if ((dr === 0 || dc === 0) && (upper === 'R' || upper === 'Q')) return true;
                            if ((dr !== 0 && dc !== 0) && (upper === 'B' || upper === 'Q')) return true;
                            if (upper === 'K' && Math.abs(r - row) <= 1 && Math.abs(c - col) <= 1) return true;
                        }}
                        break;
                    }}
                }}

                return false;
            }}

            function inCheck(board, color) {{
                const king = findKing(board, color);
                if (!king) return false;
                const enemyColor = color === 'white' ? 'black' : 'white';
                return isSquareAttacked(board, king.row, king.col, enemyColor);
            }}

            function getPseudoMovesForBoard(board, fromRow, fromCol, piece) {{
                const isWhite = pieceColor(piece) === 'white';
                const forward = isWhite ? -1 : 1;
                const moves = [];

                if (piece.toUpperCase() === 'P') {{
                    const oneStepRow = fromRow + forward;
                    if (oneStepRow >= 0 && oneStepRow < 8 && board[oneStepRow][fromCol] === '.') {{
                        moves.push({{ fromRow, fromCol, toRow: oneStepRow, toCol: fromCol, type: 'normal' }});
                        const startRow = isWhite ? 6 : 1;
                        const twoStepRow = fromRow + (2 * forward);
                        if (fromRow === startRow && board[twoStepRow][fromCol] === '.') {{
                            moves.push({{ fromRow, fromCol, toRow: twoStepRow, toCol: fromCol, type: 'double' }});
                        }}
                    }}

                    for (const offset of [-1, 1]) {{
                        const nextCol = fromCol + offset;
                        const nextRow = fromRow + forward;
                        if (nextRow < 0 || nextRow >= 8 || nextCol < 0 || nextCol >= 8) continue;
                        const targetPiece = board[nextRow][nextCol];
                        if (targetPiece !== '.' && !isFriendly(piece, targetPiece)) {{
                            moves.push({{ fromRow, fromCol, toRow: nextRow, toCol: nextCol, type: 'capture' }});
                        }}

                        if (lastMove && lastMove.piece && lastMove.piece.toLowerCase() === 'p' && Math.abs(lastMove.toRow - lastMove.fromRow) === 2 && lastMove.toRow === fromRow && lastMove.toCol === nextCol) {{
                            moves.push({{ fromRow, fromCol, toRow: nextRow, toCol: nextCol, type: 'enPassant' }});
                        }}
                    }}
                    return moves;
                }}

                if (piece.toUpperCase() === 'R') {{
                    for (const [dr, dc] of [[1,0],[-1,0],[0,1],[0,-1]]) {{
                        let r = fromRow + dr;
                        let c = fromCol + dc;
                        while (r >= 0 && r < 8 && c >= 0 && c < 8) {{
                            const target = board[r][c];
                            if (target === '.') {{
                                moves.push({{ fromRow, fromCol, toRow: r, toCol: c, type: 'normal' }});
                            }} else {{
                                if (!isFriendly(piece, target)) moves.push({{ fromRow, fromCol, toRow: r, toCol: c, type: 'capture' }});
                                break;
                            }}
                            r += dr;
                            c += dc;
                        }}
                    }}
                    return moves;
                }}

                if (piece.toUpperCase() === 'B') {{
                    for (const [dr, dc] of [[1,1],[1,-1],[-1,1],[-1,-1]]) {{
                        let r = fromRow + dr;
                        let c = fromCol + dc;
                        while (r >= 0 && r < 8 && c >= 0 && c < 8) {{
                            const target = board[r][c];
                            if (target === '.') {{
                                moves.push({{ fromRow, fromCol, toRow: r, toCol: c, type: 'normal' }});
                            }} else {{
                                if (!isFriendly(piece, target)) moves.push({{ fromRow, fromCol, toRow: r, toCol: c, type: 'capture' }});
                                break;
                            }}
                            r += dr;
                            c += dc;
                        }}
                    }}
                    return moves;
                }}

                if (piece.toUpperCase() === 'Q') {{
                    for (const [dr, dc] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]]) {{
                        let r = fromRow + dr;
                        let c = fromCol + dc;
                        while (r >= 0 && r < 8 && c >= 0 && c < 8) {{
                            const target = board[r][c];
                            if (target === '.') {{
                                moves.push({{ fromRow, fromCol, toRow: r, toCol: c, type: 'normal' }});
                            }} else {{
                                if (!isFriendly(piece, target)) moves.push({{ fromRow, fromCol, toRow: r, toCol: c, type: 'capture' }});
                                break;
                            }}
                            r += dr;
                            c += dc;
                        }}
                    }}
                    return moves;
                }}

                if (piece.toUpperCase() === 'N') {{
                    for (const [dr, dc] of [[2,1],[2,-1],[-2,1],[-2,-1],[1,2],[1,-2],[-1,2],[-1,-2]]) {{
                        const r = fromRow + dr;
                        const c = fromCol + dc;
                        if (r < 0 || r >= 8 || c < 0 || c >= 8) continue;
                        const target = board[r][c];
                        if (target === '.' || !isFriendly(piece, target)) {{
                            moves.push({{ fromRow, fromCol, toRow: r, toCol: c, type: target === '.' ? 'normal' : 'capture' }});
                        }}
                    }}
                    return moves;
                }}

                if (piece.toUpperCase() === 'K') {{
                    for (let r = fromRow - 1; r <= fromRow + 1; r++) {{
                        for (let c = fromCol - 1; c <= fromCol + 1; c++) {{
                            if (r < 0 || r >= 8 || c < 0 || c >= 8) continue;
                            if (r === fromRow && c === fromCol) continue;
                            const target = board[r][c];
                            if (target === '.' || !isFriendly(piece, target)) {{
                                moves.push({{ fromRow, fromCol, toRow: r, toCol: c, type: target === '.' ? 'normal' : 'capture' }});
                            }}
                        }}
                    }}

                    const color = pieceColor(piece);
                    const homeRow = isWhite ? 7 : 0;
                    const rook = isWhite ? 'R' : 'r';
                    const enemyColor = isWhite ? 'black' : 'white';
                    if (fromRow === homeRow && fromCol === 4 && !inCheck(board, color)) {{
                        const kingSideRight = isWhite ? castlingRights.whiteKingSide : castlingRights.blackKingSide;
                        if (kingSideRight && board[homeRow][7] === rook && board[homeRow][5] === '.' && board[homeRow][6] === '.' && !isSquareAttacked(board, homeRow, 5, enemyColor) && !isSquareAttacked(board, homeRow, 6, enemyColor)) {{
                            moves.push({{ fromRow, fromCol, toRow: homeRow, toCol: 6, type: 'castleKing' }});
                        }}

                        const queenSideRight = isWhite ? castlingRights.whiteQueenSide : castlingRights.blackQueenSide;
                        if (queenSideRight && board[homeRow][0] === rook && board[homeRow][1] === '.' && board[homeRow][2] === '.' && board[homeRow][3] === '.' && !isSquareAttacked(board, homeRow, 3, enemyColor) && !isSquareAttacked(board, homeRow, 2, enemyColor)) {{
                            moves.push({{ fromRow, fromCol, toRow: homeRow, toCol: 2, type: 'castleQueen' }});
                        }}
                    }}
                    return moves;
                }}

                return moves;
            }}

            function applyMove(board, move) {{
                const next = cloneBoard(board);
                const piece = next[move.fromRow][move.fromCol];
                next[move.fromRow][move.fromCol] = '.';

                if (move.type === 'enPassant') {{
                    next[move.fromRow][move.toCol] = '.';
                }}

                if (move.type === 'castleKing') {{
                    next[move.fromRow][5] = next[move.fromRow][7];
                    next[move.fromRow][7] = '.';
                }} else if (move.type === 'castleQueen') {{
                    next[move.fromRow][3] = next[move.fromRow][0];
                    next[move.fromRow][0] = '.';
                }}

                if (piece.toLowerCase() === 'p' && ((piece === 'P' && move.toRow === 0) || (piece === 'p' && move.toRow === 7))) {{
                    next[move.toRow][move.toCol] = piece === 'P' ? 'Q' : 'q';
                    return next;
                }}

                next[move.toRow][move.toCol] = piece;
                return next;
            }}

            function isPromotion(piece, toRow) {{
                return piece === 'P' && toRow === 0 || piece === 'p' && toRow === 7;
            }}

            function choosePromotionPiece(piece) {{
                const answer = window.prompt('Promote to queen, rook, bishop, or knight (Q/R/B/N):', 'Q');
                const requested = (answer || 'Q').trim().toUpperCase();
                const choice = 'QRBN'.includes(requested) ? requested : 'Q';
                const selectedPiece = piece === 'P' ? choice : choice.toLowerCase();
                const glyphs = {{ Q: '♕', R: '♖', B: '♗', N: '♘', q: '♛', r: '♜', b: '♝', n: '♞' }};
                return {{ piece: selectedPiece, glyph: glyphs[selectedPiece] }};
            }}

            function updateCastlingRights(piece, move, capturedPiece) {{
                const next = {{ ...castlingRights }};
                const color = pieceColor(piece);
                if (piece === 'K') {{ next.whiteKingSide = false; next.whiteQueenSide = false; }}
                if (piece === 'k') {{ next.blackKingSide = false; next.blackQueenSide = false; }}
                if (piece === 'R' && move.fromRow === 7 && move.fromCol === 0) next.whiteQueenSide = false;
                if (piece === 'R' && move.fromRow === 7 && move.fromCol === 7) next.whiteKingSide = false;
                if (piece === 'r' && move.fromRow === 0 && move.fromCol === 0) next.blackQueenSide = false;
                if (piece === 'r' && move.fromRow === 0 && move.fromCol === 7) next.blackKingSide = false;
                if (capturedPiece === 'R' && move.toRow === 7 && move.toCol === 0) next.whiteQueenSide = false;
                if (capturedPiece === 'R' && move.toRow === 7 && move.toCol === 7) next.whiteKingSide = false;
                if (capturedPiece === 'r' && move.toRow === 0 && move.toCol === 0) next.blackQueenSide = false;
                if (capturedPiece === 'r' && move.toRow === 0 && move.toCol === 7) next.blackKingSide = false;
                return next;
            }}

            function legalMovesForColor(board, color, capturesOnly = false, stopAfterFirst = false) {{
                const moves = [];
                for (let r = 0; r < 8; r++) {{
                    for (let c = 0; c < 8; c++) {{
                        const piece = board[r][c];
                        if (!piece || piece === '.' || pieceColor(piece) !== color) continue;
                        const pseudoMoves = getPseudoMovesForBoard(board, r, c, piece);
                        for (const move of pseudoMoves) {{
                            const target = board[move.toRow][move.toCol];
                            if (target.toLowerCase() === 'k') continue;
                            if (capturesOnly && target === '.' && move.type !== 'enPassant'
                                && !isPromotion(piece, move.toRow)) continue;
                            const nextBoard = applyMove(board, move);
                            if (!inCheck(nextBoard, color)) {{
                                const legalMove = {{ ...move, captured: board[move.toRow][move.toCol] }};
                                if (stopAfterFirst) return [legalMove];
                                moves.push(legalMove);
                            }}
                        }}
                    }}
                }}
                return moves;
            }}

            function validateMove(board, fromRow, fromCol, toRow, toCol, moveType = null) {{
                const piece = board[fromRow][fromCol];
                if (piece === '.') return false;
                if (board[toRow][toCol].toLowerCase() === 'k') return false;
                const pseudoMoves = getPseudoMovesForBoard(board, fromRow, fromCol, piece);
                const matches = pseudoMoves.filter((move) => move.toRow === toRow && move.toCol === toCol && (!moveType || move.type === moveType));
                if (!matches.length) return false;
                const nextBoard = applyMove(board, matches[0]);
                return !inCheck(nextBoard, pieceColor(piece));
            }}

            function evaluateBoard(board) {{
                let score = 0;
                let phase = 0;
                const pawnFiles = {{ white: Array(8).fill(0), black: Array(8).fill(0) }};
                const bishops = {{ white: 0, black: 0 }};
                for (const row of board) {{
                    for (const piece of row) {{
                        if (piece === '.') continue;
                        const type = piece.toLowerCase();
                        if (type === 'n' || type === 'b') phase++;
                        if (type === 'r') phase += 2;
                        if (type === 'q') phase += 4;
                    }}
                }}
                phase = Math.min(24, phase);
                for (let r = 0; r < 8; r++) {{
                    for (let c = 0; c < 8; c++) {{
                        const piece = board[r][c];
                        if (piece === '.') continue;
                        const color = pieceColor(piece);
                        const sign = color === 'white' ? 1 : -1;
                        const type = piece.toLowerCase();
                        const value = PIECE_VALUES[piece] || 0;
                        const advance = color === 'white' ? 6 - r : r - 1;
                        const centerDistance = Math.abs(3.5 - r) + Math.abs(3.5 - c);
                        let positional = 0;
                        score += sign * value;

                        if (type === 'p') {{
                            pawnFiles[color][c]++;
                            positional += Math.max(0, advance) * 8;
                            if (c === 3 || c === 4) positional += 12;
                            if (r === 3 || r === 4) positional += 8;
                            let passed = true;
                            const enemyPawn = color === 'white' ? 'p' : 'P';
                            for (let file = Math.max(0, c - 1); file <= Math.min(7, c + 1); file++) {{
                                for (let rank = color === 'white' ? r - 1 : r + 1;
                                    rank >= 0 && rank < 8;
                                    rank += color === 'white' ? -1 : 1) {{
                                    if (board[rank][file] === enemyPawn) {{
                                        passed = false;
                                        break;
                                    }}
                                }}
                                if (!passed) break;
                            }}
                            if (passed) positional += Math.max(0, advance) ** 2 * 7;
                        }} else if (type === 'n') {{
                            positional += Math.max(0, 7 - centerDistance) * 10;
                        }} else if (type === 'b') {{
                            bishops[color]++;
                            positional += Math.max(0, 7 - centerDistance) * 5;
                        }} else if (type === 'r') {{
                            if ((color === 'white' && r === 1) || (color === 'black' && r === 6)) positional += 18;
                            const ownPawn = color === 'white' ? 'P' : 'p';
                            const enemyPawn = color === 'white' ? 'p' : 'P';
                            let ownPawnOnFile = false;
                            let enemyPawnOnFile = false;
                            for (let rank = 0; rank < 8; rank++) {{
                                if (board[rank][c] === ownPawn) ownPawnOnFile = true;
                                if (board[rank][c] === enemyPawn) enemyPawnOnFile = true;
                            }}
                            if (!ownPawnOnFile) positional += enemyPawnOnFile ? 12 : 24;
                        }} else if (type === 'k') {{
                            const endgame = Math.max(0, 1 - phase / 24);
                            positional += Math.round((7 - centerDistance) * 10 * endgame);
                            positional -= Math.round((color === 'white' ? 7 - r : r) * 8 * (1 - endgame));
                            const shieldRow = r + (color === 'white' ? -1 : 1);
                            const ownPawn = color === 'white' ? 'P' : 'p';
                            let shieldPawns = 0;
                            for (let file = Math.max(0, c - 1); file <= Math.min(7, c + 1); file++) {{
                                if (shieldRow >= 0 && shieldRow < 8 && board[shieldRow][file] === ownPawn) shieldPawns++;
                            }}
                            positional += Math.round((shieldPawns - 2) * 12 * (1 - endgame));
                        }}
                        score += sign * positional;
                    }}
                }}
                for (const color of ['white', 'black']) {{
                    const sign = color === 'white' ? 1 : -1;
                    if (bishops[color] >= 2) score += sign * 30;
                    for (let file = 0; file < 8; file++) {{
                        if (pawnFiles[color][file] > 1) score -= sign * (pawnFiles[color][file] - 1) * 14;
                        if (pawnFiles[color][file]
                            && (file === 0 || pawnFiles[color][file - 1] === 0)
                            && (file === 7 || pawnFiles[color][file + 1] === 0)) score -= sign * 12;
                    }}
                }}
                return score;
            }}

            let hardSearchDeadline = 0;
            const hardTranspositionTable = new Map();
            let hardKillerMoves = [];
            let hardHistoryScores = new Map();

            function storeHardTransposition(key, entry) {{
                const existing = hardTranspositionTable.get(key);
                if (existing && existing.depth > entry.depth) return;
                if (existing) {{
                    hardTranspositionTable.delete(key);
                }} else if (hardTranspositionTable.size >= 150000) {{
                    const oldestKey = hardTranspositionTable.keys().next().value;
                    const oldestEntry = hardTranspositionTable.get(oldestKey);
                    if (oldestEntry && oldestEntry.depth > entry.depth) return;
                    hardTranspositionTable.delete(oldestKey);
                }}
                hardTranspositionTable.set(key, entry);
            }}

            function searchMoveKey(move) {{
                return `${{move.fromRow}}${{move.fromCol}}${{move.toRow}}${{move.toCol}}`;
            }}

            function boardKey(board, maximizingPlayer) {{
                const epKey = lastMove && lastMove.piece && lastMove.piece.toLowerCase() === 'p'
                    ? `${{lastMove.toRow}}${{lastMove.toCol}}${{Math.abs(lastMove.toRow - lastMove.fromRow)}}`
                    : '-';
                const rightsKey = Object.values(castlingRights).map((right) => right ? '1' : '0').join('');
                return `${{board.map((row) => row.join('')).join('')}}:${{maximizingPlayer ? 'w' : 'b'}}:${{epKey}}:${{rightsKey}}`;
            }}

            function orderSearchMoves(board, moves, preferredMove = null, ply = 0) {{
                return moves.map((move) => {{
                    const piece = board[move.fromRow][move.fromCol];
                    const attacker = PIECE_VALUES[piece] || 0;
                    const victimPiece = move.type === 'enPassant' ? (piece === 'P' ? 'p' : 'P') : move.captured;
                    const victim = PIECE_VALUES[victimPiece] || 0;
                    const promotionBonus = isPromotion(piece, move.toRow) ? 800 : 0;
                    const moveKey = searchMoveKey(move);
                    const preferredBonus = preferredMove && moveKey === searchMoveKey(preferredMove) ? 1000000 : 0;
                    const killers = hardKillerMoves[ply] || [];
                    const killerBonus = move.captured === '.' && move.type !== 'enPassant'
                        ? (killers[0] === moveKey ? 90000 : killers[1] === moveKey ? 80000 : 0)
                        : 0;
                    const historyBonus = move.captured === '.' && move.type !== 'enPassant'
                        ? (hardHistoryScores.get(`${{piece}}${{moveKey}}`) || 0)
                        : 0;
                    return {{ move, score: preferredBonus + killerBonus + promotionBonus + historyBonus + (victim ? 1000 + victim - attacker / 10 : 0) }};
                }}).sort((a, b) => b.score - a.score).map((item) => item.move);
            }}

            function hasNullMoveMaterial(board, color) {{
                for (const row of board) {{
                    for (const piece of row) {{
                        if (piece !== '.' && pieceColor(piece) === color
                            && (piece.toLowerCase() === 'r' || piece.toLowerCase() === 'q')) return true;
                    }}
                }}
                return false;
            }}

            function quiescence(board, maximizingPlayer, alpha, beta, depth) {{
                if (Date.now() >= hardSearchDeadline) throw new Error('search-time-limit');
                const color = maximizingPlayer ? 'white' : 'black';
                const checked = inCheck(board, color);
                const standPat = checked ? 0 : evaluateBoard(board);
                let moves = legalMovesForColor(board, color, !checked);

                if (!moves.length) {{
                    if (checked) return maximizingPlayer ? -100000 + depth : 100000 - depth;
                    return legalMovesForColor(board, color, false, true).length ? standPat : 0;
                }}
                if (depth >= 5) {{
                    if (!checked) return standPat;
                    let bestEvasionScore = maximizingPlayer ? -Infinity : Infinity;
                    for (const move of moves) {{
                        if (Date.now() >= hardSearchDeadline) throw new Error('search-time-limit');
                        const priorLastMove = lastMove;
                        const priorCastlingRights = castlingRights;
                        const movedPiece = board[move.fromRow][move.fromCol];
                        const nextBoard = applyMove(board, move);
                        let score;
                        try {{
                            lastMove = {{ fromRow: move.fromRow, fromCol: move.fromCol, toRow: move.toRow, toCol: move.toCol, piece: movedPiece }};
                            castlingRights = updateCastlingRights(movedPiece, move, board[move.toRow][move.toCol]);
                            const nextColor = maximizingPlayer ? 'black' : 'white';
                            const replies = legalMovesForColor(nextBoard, nextColor);
                            score = !replies.length && inCheck(nextBoard, nextColor)
                                ? (nextColor === 'white' ? -100000 + depth : 100000 - depth)
                                : !replies.length ? 0 : evaluateBoard(nextBoard);
                        }} finally {{
                            lastMove = priorLastMove;
                            castlingRights = priorCastlingRights;
                        }}
                        bestEvasionScore = maximizingPlayer
                            ? Math.max(bestEvasionScore, score)
                            : Math.min(bestEvasionScore, score);
                    }}
                    return bestEvasionScore;
                }}

                if (!checked) {{
                    if (maximizingPlayer) {{
                        if (standPat >= beta) return standPat;
                        alpha = Math.max(alpha, standPat);
                    }} else {{
                        if (standPat <= alpha) return standPat;
                        beta = Math.min(beta, standPat);
                    }}
                    if (!moves.length) return standPat;
                }}

                moves = orderSearchMoves(board, moves);
                let bestScore = checked ? (maximizingPlayer ? -Infinity : Infinity) : standPat;
                for (const move of moves) {{
                    const priorLastMove = lastMove;
                    const priorCastlingRights = castlingRights;
                    const movedPiece = board[move.fromRow][move.fromCol];
                    const nextBoard = applyMove(board, move);
                    let score;
                    try {{
                        lastMove = {{ fromRow: move.fromRow, fromCol: move.fromCol, toRow: move.toRow, toCol: move.toCol, piece: movedPiece }};
                        castlingRights = updateCastlingRights(movedPiece, move, board[move.toRow][move.toCol]);
                        score = quiescence(nextBoard, !maximizingPlayer, alpha, beta, depth + 1);
                    }} finally {{
                        lastMove = priorLastMove;
                        castlingRights = priorCastlingRights;
                    }}

                    if (maximizingPlayer) {{
                        bestScore = Math.max(bestScore, score);
                        alpha = Math.max(alpha, bestScore);
                    }} else {{
                        bestScore = Math.min(bestScore, score);
                        beta = Math.min(beta, bestScore);
                    }}
                    if (beta <= alpha) break;
                }}
                return bestScore;
            }}

            function minimax(board, depth, maximizingPlayer, alpha, beta, ply = 0, allowNullMove = true) {{
                if (Date.now() >= hardSearchDeadline) throw new Error('search-time-limit');
                if (depth === 0) return quiescence(board, maximizingPlayer, alpha, beta, 0);
                const color = maximizingPlayer ? 'white' : 'black';
                const checked = inCheck(board, color);
                if (checked && ply < 12) depth++;
                const searchAlpha = alpha;
                const searchBeta = beta;
                const key = boardKey(board, maximizingPlayer);
                const cached = hardTranspositionTable.get(key);
                if (cached && cached.depth >= depth) {{
                    if (cached.flag === 'exact') return cached.score;
                    if (cached.flag === 'lower') alpha = Math.max(alpha, cached.score);
                    if (cached.flag === 'upper') beta = Math.min(beta, cached.score);
                    if (alpha >= beta) return cached.score;
                }}

                let moves = legalMovesForColor(board, color);
                if (!moves.length) {{
                    if (checked) {{
                        return maximizingPlayer ? -100000 - depth : 100000 + depth;
                    }}
                    return 0;
                }}

                const hasCutoffWindow = maximizingPlayer
                    ? Number.isFinite(beta)
                    : Number.isFinite(alpha);
                if (allowNullMove && depth >= 4 && !checked && hasCutoffWindow
                    && hasNullMoveMaterial(board, color)) {{
                    const priorLastMove = lastMove;
                    let nullScore;
                    try {{
                        lastMove = null;
                        nullScore = maximizingPlayer
                            ? minimax(board, depth - 3, false, beta - 1, beta, ply + 1, false)
                            : minimax(board, depth - 3, true, alpha, alpha + 1, ply + 1, false);
                    }} finally {{
                        lastMove = priorLastMove;
                    }}
                    if (maximizingPlayer ? nullScore >= beta : nullScore <= alpha) return nullScore;
                }}

                moves = orderSearchMoves(board, moves, cached?.bestMove, ply);
                let bestScore = maximizingPlayer ? -Infinity : Infinity;
                let bestMove = null;
                let searchedMoves = 0;
                const opponentColor = maximizingPlayer ? 'black' : 'white';

                for (const move of moves) {{
                    const priorLastMove = lastMove;
                    const priorCastlingRights = castlingRights;
                    const movedPiece = board[move.fromRow][move.fromCol];
                    const nextBoard = applyMove(board, move);
                    let score;
                    try {{
                        lastMove = {{ fromRow: move.fromRow, fromCol: move.fromCol, toRow: move.toRow, toCol: move.toCol, piece: movedPiece }};
                        castlingRights = updateCastlingRights(movedPiece, move, board[move.toRow][move.toCol]);
                        const quietMove = move.captured === '.' && move.type !== 'enPassant'
                            && !isPromotion(movedPiece, move.toRow);
                        const reduction = depth >= 3 && searchedMoves >= 3 && !checked && quietMove
                            && !inCheck(nextBoard, opponentColor)
                            ? (depth >= 6 && searchedMoves >= 8 ? 2 : 1)
                            : 0;
                        if (searchedMoves === 0) {{
                            score = minimax(nextBoard, depth - 1, !maximizingPlayer, alpha, beta, ply + 1);
                        }} else if (maximizingPlayer) {{
                            const nullBeta = Math.min(beta, alpha + 1);
                            score = minimax(nextBoard, depth - 1 - reduction, false, alpha, nullBeta, ply + 1);
                            if (reduction && score > alpha) {{
                                score = minimax(nextBoard, depth - 1, false, alpha, nullBeta, ply + 1);
                            }}
                            if (score > alpha && score < beta) {{
                                score = minimax(nextBoard, depth - 1, false, alpha, beta, ply + 1);
                            }}
                        }} else {{
                            const nullAlpha = Math.max(alpha, beta - 1);
                            score = minimax(nextBoard, depth - 1 - reduction, true, nullAlpha, beta, ply + 1);
                            if (reduction && score < beta) {{
                                score = minimax(nextBoard, depth - 1, true, nullAlpha, beta, ply + 1);
                            }}
                            if (score < beta && score > alpha) {{
                                score = minimax(nextBoard, depth - 1, true, alpha, beta, ply + 1);
                            }}
                        }}
                    }} finally {{
                        lastMove = priorLastMove;
                        castlingRights = priorCastlingRights;
                    }}
                    searchedMoves++;

                    if (maximizingPlayer ? score > bestScore : score < bestScore) {{
                        bestScore = score;
                        bestMove = move;
                    }}
                    if (maximizingPlayer) alpha = Math.max(alpha, bestScore);
                    else beta = Math.min(beta, bestScore);
                    if (beta <= alpha) {{
                        if (move.captured === '.' && move.type !== 'enPassant' && !isPromotion(movedPiece, move.toRow)) {{
                            const moveKey = searchMoveKey(move);
                            const killers = hardKillerMoves[ply] || [];
                            if (killers[0] !== moveKey) hardKillerMoves[ply] = [moveKey, killers[0]].filter(Boolean).slice(0, 2);
                            const historyKey = `${{movedPiece}}${{moveKey}}`;
                            hardHistoryScores.set(historyKey, Math.min(10000, (hardHistoryScores.get(historyKey) || 0) + depth * depth));
                        }}
                        break;
                    }}
                }}

                const flag = bestScore <= searchAlpha ? 'upper'
                    : bestScore >= searchBeta ? 'lower' : 'exact';
                storeHardTransposition(key, {{ depth, score: bestScore, bestMove, flag }});
                return bestScore;
            }}

            function chooseBotMove() {{
                const board = getBoardState();
                const legalMoves = legalMovesForColor(board, 'black');
                if (!legalMoves.length) return null;

                if (botDifficulty === 'easy') {{
                    return legalMoves[Math.floor(Math.random() * legalMoves.length)];
                }}

                if (botDifficulty === 'medium') {{
                    const scored = legalMoves.map((move) => {{
                        const nextBoard = applyMove(board, move);
                        const captureValue = move.captured !== '.' ? PIECE_VALUES[move.captured] || 0 : 0;
                        return {{ move, score: evaluateBoard(nextBoard) + captureValue * 0.4 + Math.random() * 20 }};
                    }});
                    scored.sort((a, b) => b.score - a.score);
                    return scored[0].move;
                }}

                let bestMove = legalMoves[0];
                const searchTimeMs = selectedTimeControl === '0'
                    ? 1000
                    : Math.min(1000, Math.max(100, Number(selectedTimeControl) * 100));
                hardSearchDeadline = Date.now() + searchTimeMs;
                hardTranspositionTable.clear();
                hardKillerMoves = [];
                hardHistoryScores = new Map();
                const orderedMoves = orderSearchMoves(board, legalMoves);
                let previousBestMoveKey = null;
                let previousBestScore = null;
                let stableIterations = 0;
                for (let depth = 1; depth <= 64; depth++) {{
                    let iterationBestMove = bestMove;
                    let iterationBestScore = Infinity;
                    let beta = Infinity;
                    let completed = true;

                    try {{
                        const rootMoves = orderSearchMoves(board, orderedMoves, bestMove);
                        for (const move of rootMoves) {{
                            const priorLastMove = lastMove;
                            const priorCastlingRights = castlingRights;
                            const movedPiece = board[move.fromRow][move.fromCol];
                            const nextBoard = applyMove(board, move);
                            let score;
                            try {{
                                lastMove = {{ fromRow: move.fromRow, fromCol: move.fromCol, toRow: move.toRow, toCol: move.toCol, piece: movedPiece }};
                                castlingRights = updateCastlingRights(movedPiece, move, board[move.toRow][move.toCol]);
                                score = minimax(nextBoard, depth - 1, true, -Infinity, beta, 1);
                            }} finally {{
                                lastMove = priorLastMove;
                                castlingRights = priorCastlingRights;
                            }}

                            if (score < iterationBestScore) {{
                                iterationBestScore = score;
                                iterationBestMove = move;
                            }}
                            beta = Math.min(beta, iterationBestScore);
                        }}
                    }} catch (error) {{
                        if (error.message !== 'search-time-limit') throw error;
                        completed = false;
                    }}

                    if (completed) bestMove = iterationBestMove;
                    if (!completed) break;
                    const currentBestMoveKey = searchMoveKey(bestMove);
                    const stableMove = currentBestMoveKey === previousBestMoveKey;
                    const stableScore = previousBestScore !== null
                        && Math.abs(iterationBestScore - previousBestScore) <= 20;
                    stableIterations = stableMove && stableScore ? stableIterations + 1 : 0;
                    previousBestMoveKey = currentBestMoveKey;
                    previousBestScore = iterationBestScore;
                    if (depth >= 6 && stableIterations >= 2) break;
                }}
                return bestMove;
            }}

            function updateStatusText() {{
                const board = getBoardState();
                const whiteMoves = legalMovesForColor(board, 'white');
                const blackMoves = legalMovesForColor(board, 'black');
                const whiteInCheck = inCheck(board, 'white');
                const blackInCheck = inCheck(board, 'black');

                if (currentTurn === 'white' && whiteMoves.length === 0) {{
                    statusBox.textContent = whiteInCheck ? 'Checkmate! Black wins' : 'Stalemate';
                    return whiteInCheck ? 'black' : 'draw';
                }}
                if (currentTurn === 'black' && blackMoves.length === 0) {{
                    statusBox.textContent = blackInCheck ? 'Checkmate! White wins' : 'Stalemate';
                    return blackInCheck ? 'white' : 'draw';
                }}
                if (whiteInCheck) {{
                    statusBox.textContent = 'White is in check';
                    return null;
                }}
                if (blackInCheck) {{
                    statusBox.textContent = 'Black is in check';
                    return null;
                }}
                statusBox.textContent = currentTurn === 'white' ? 'White to move' : 'Black to move';
                return null;
            }}

            function formatClock(milliseconds) {{
                const totalSeconds = Math.ceil(Math.max(0, milliseconds) / 1000);
                return `${{Math.floor(totalSeconds / 60)}}:${{String(totalSeconds % 60).padStart(2, '0')}}`;
            }}

            function updateClockDisplay() {{
                if (!clockDisplay) return;
                if (selectedTimeControl === '0') {{
                    clockDisplay.textContent = 'Untimed game';
                    return;
                }}
                clockDisplay.textContent = `White ${{formatClock(remainingClockMs.white)}}  |  Black ${{formatClock(remainingClockMs.black)}}`;
            }}

            function finishBotGame(outcome, resultText) {{
                if (gameEnded) return;
                gameEnded = true;
                moveLock = true;
                if (clockInterval) clearInterval(clockInterval);
                clockInterval = null;
                statusBox.textContent = resultText;
            }}

            function syncClock() {{
                if (gameMode !== 'bot' || selectedTimeControl === '0' || gameEnded) return true;
                const now = Date.now();
                remainingClockMs[currentTurn] -= now - clockLastUpdatedAt;
                clockLastUpdatedAt = now;
                if (remainingClockMs[currentTurn] <= 0) {{
                    remainingClockMs[currentTurn] = 0;
                    updateClockDisplay();
                    const loser = currentTurn;
                    const winner = loser === 'white' ? 'black' : 'white';
                    finishBotGame(winner, `${{loser === 'white' ? 'White' : 'Black'}} ran out of time. ${{winner === 'white' ? 'White' : 'Black'}} wins.`);
                    return false;
                }}
                updateClockDisplay();
                return true;
            }}

            function startClock() {{
                if (clockInterval) clearInterval(clockInterval);
                clockInterval = null;
                const initialMs = Number(selectedTimeControl) * 60 * 1000;
                remainingClockMs = {{ white: initialMs, black: initialMs }};
                clockLastUpdatedAt = Date.now();
                updateClockDisplay();
                if (gameMode === 'bot' && selectedTimeControl !== '0') {{
                    clockInterval = setInterval(syncClock, 100);
                }}
            }}

            function applyPieceMove(fromSquare, toSquare, moveData = null) {{
                if (gameMode === 'bot' && !syncClock()) return false;
                const fromRow = Number(fromSquare.dataset.row);
                const fromCol = Number(fromSquare.dataset.col);
                const toRow = Number(toSquare.dataset.row);
                const toCol = Number(toSquare.dataset.col);
                const piece = fromSquare.querySelector('.piece');
                const board = getBoardState();

                if (!piece) return false;
                const move = getPseudoMovesForBoard(board, fromRow, fromCol, piece.dataset.piece)
                    .find((candidate) => candidate.toRow === toRow && candidate.toCol === toCol);
                if (!move || !validateMove(board, fromRow, fromCol, toRow, toCol, move.type)) return false;

                const nextBoard = applyMove(board, move);
                if (inCheck(nextBoard, pieceColor(piece.dataset.piece))) return false;

                const movedPiece = piece.dataset.piece;
                const capturedPiece = move.type === 'enPassant' ? board[fromRow][toCol] : board[toRow][toCol];
                castlingRights = updateCastlingRights(movedPiece, move, capturedPiece);
                if (move.type === 'enPassant') {{
                    // En passant removes the pawn beside the destination square.
                    boardSquares[fromRow * 8 + toCol].querySelector('.piece')?.remove();
                }}
                if (move.type === 'castleKing' || move.type === 'castleQueen') {{
                    const rookFromCol = move.type === 'castleKing' ? 7 : 0;
                    const rookToCol = move.type === 'castleKing' ? 5 : 3;
                    const rook = boardSquares[fromRow * 8 + rookFromCol].querySelector('.piece');
                    if (rook) boardSquares[fromRow * 8 + rookToCol].appendChild(rook);
                }}
                toSquare.appendChild(piece);
                const targetPiece = toSquare.querySelector('.piece');
                if (targetPiece && targetPiece !== piece) targetPiece.remove();
                if (piece.dataset.piece.toLowerCase() === 'p' && isPromotion(piece.dataset.piece, toRow)) {{
                    const promotion = choosePromotionPiece(piece.dataset.piece);
                    piece.dataset.piece = promotion.piece;
                    piece.textContent = promotion.glyph;
                }}

                lastMove = {{
                    fromRow,
                    fromCol,
                    toRow,
                    toCol,
                    piece: movedPiece,
                    type: move.type
                }};
                gameStarted = true;
                updateStatusText();
                return true;
            }}

            function markValidTargets(sourceSquare) {{
                const board = getBoardState();
                const piece = sourceSquare.querySelector('.piece');
                if (!piece) return;
                const row = Number(sourceSquare.dataset.row);
                const col = Number(sourceSquare.dataset.col);
                const legalMoves = legalMovesForColor(board, pieceColor(piece.dataset.piece));
                boardSquares.forEach((square) => square.classList.remove('valid-drop'));
                for (const move of legalMoves) {{
                    if (move.fromRow !== row || move.fromCol !== col) continue;
                    const targetSquare = document.querySelector(`#square-${{String.fromCharCode(97 + move.toCol)}}${{8 - move.toRow}}`);
                    if (targetSquare) targetSquare.classList.add('valid-drop');
                }}
            }}

            function clearSelection() {{
                selectedSquare = null;
                boardSquares.forEach((square) => square.classList.remove('selected', 'valid-drop'));
            }}

            function canMoveCurrentSide() {{
                return currentTurn === 'white';
            }}

            botTimeControlSelect.addEventListener('change', () => {{
                if (gameStarted || gameEnded) {{
                    botTimeControlSelect.value = selectedTimeControl;
                    return;
                }}
                selectedTimeControl = botTimeControlSelect.value;
                localStorage.setItem('chessBotTimeControl', selectedTimeControl);
                startClock();
            }});

            document.getElementById('offer-draw').addEventListener('click', async () => {{
                if (gameMode === 'bot') {{
                    if (moveLock || gameEnded || !syncClock()) return;
                    const botAdvantage = -evaluateBoard(getBoardState());
                    if (botAdvantage > 150) {{
                        statusBox.textContent = 'The bot declined the draw and wants to keep playing';
                        return;
                    }}
                    finishBotGame('draw', 'The bot accepted your draw offer');
                    return;
                }}
            }});
            document.getElementById('resign-game').addEventListener('click', async () => {{
                if (!confirm('Resign this game?')) return;
                if (gameMode === 'bot') {{
                    if (gameEnded || !syncClock()) return;
                    finishBotGame('black', 'White resigned. Black wins.');
                    return;
                }}
            }});

            function finishHumanTurn() {{
                if (gameMode === 'bot' && !syncClock()) return;
                currentTurn = 'black';
                disableBotDragControls();
                const outcome = updateStatusText();
                if (gameMode === 'bot' && outcome) {{
                    finishBotGame(outcome, statusBox.textContent);
                }} else if (gameMode === 'bot') {{
                    clockLastUpdatedAt = Date.now();
                    setTimeout(runBotTurn, 0);
                }}
            }}

            function handleSquareClick(square) {{
                if (moveLock || !canMoveCurrentSide()) return;
                if (selectedSquare && applyPieceMove(selectedSquare, square)) {{
                    clearSelection();
                    finishHumanTurn();
                    return;
                }}

                const piece = square.querySelector('.piece');
                const selectableColor = currentTurn;
                if (piece && pieceColor(piece.dataset.piece) === selectableColor) {{
                    clearSelection();
                    selectedSquare = square;
                    square.classList.add('selected');
                    markValidTargets(square);
                }} else {{
                    clearSelection();
                }}
            }}

            function disableBotDragControls() {{
                document.querySelectorAll('.piece').forEach((piece) => {{
                    const color = pieceColor(piece.dataset.piece);
                    const canMove = color === 'white' && currentTurn === 'white';
                    piece.setAttribute('draggable', canMove);
                }});
            }}

            function runBotTurn() {{
                if (moveLock || gameMode !== 'bot' || gameEnded || !syncClock()) return;
                moveLock = true;
                const move = chooseBotMove();
                if (!syncClock()) return;
                if (!move) {{
                    moveLock = false;
                    const outcome = updateStatusText();
                    if (outcome) finishBotGame(outcome, statusBox.textContent);
                    return;
                }}

                const fromSquare = document.querySelector(pickSquareId(move.fromRow, move.fromCol));
                const toSquare = document.querySelector(pickSquareId(move.toRow, move.toCol));
                if (fromSquare && toSquare) {{
                    const piece = fromSquare.querySelector('.piece');
                    if (piece) {{
                        const board = getBoardState();
                        const capturedPiece = move.type === 'enPassant' ? board[move.fromRow][move.toCol] : board[move.toRow][move.toCol];
                        castlingRights = updateCastlingRights(piece.dataset.piece, move, capturedPiece);
                        if (move.type === 'enPassant') {{
                            boardSquares[move.fromRow * 8 + move.toCol].querySelector('.piece')?.remove();
                        }}
                        if (move.type === 'castleKing' || move.type === 'castleQueen') {{
                            const rookFromCol = move.type === 'castleKing' ? 7 : 0;
                            const rookToCol = move.type === 'castleKing' ? 5 : 3;
                            const rook = boardSquares[move.fromRow * 8 + rookFromCol].querySelector('.piece');
                            if (rook) boardSquares[move.fromRow * 8 + rookToCol].appendChild(rook);
                        }}
                        const targetPiece = toSquare.querySelector('.piece');
                        toSquare.appendChild(piece);
                        if (targetPiece && targetPiece !== piece) targetPiece.remove();
                        const promotedPiece = piece.dataset.piece.toLowerCase() === 'p' && isPromotion(piece.dataset.piece, move.toRow);
                        if (promotedPiece) {{
                            const newPiece = piece.dataset.piece === 'P' ? 'Q' : 'q';
                            piece.dataset.piece = newPiece;
                            piece.textContent = newPiece === 'Q' ? '♕' : '♛';
                        }}
                        lastMove = {{ fromRow: move.fromRow, fromCol: move.fromCol, toRow: move.toRow, toCol: move.toCol, piece: piece.dataset.piece, type: move.type || 'normal' }};
                    }}
                }}
                if (!syncClock()) return;
                currentTurn = 'white';
                clockLastUpdatedAt = Date.now();
                moveLock = false;
                disableBotDragControls();
                const outcome = updateStatusText();
                if (outcome) finishBotGame(outcome, statusBox.textContent);
            }}

            boardSquares.forEach((square) => {{
                square.addEventListener('click', () => handleSquareClick(square));

                square.addEventListener('dragover', (event) => {{
                    event.preventDefault();
                    if (!dragState || moveLock || !canMoveCurrentSide()) return;
                    const row = Number(square.dataset.row);
                    const col = Number(square.dataset.col);
                    const board = getBoardState();
                    if (validateMove(board, dragState.fromRow, dragState.fromCol, row, col)) {{
                        square.classList.add('valid-drop');
                    }}
                }});

                square.addEventListener('dragleave', () => {{
                    square.classList.remove('valid-drop');
                }});

                square.addEventListener('drop', (event) => {{
                    event.preventDefault();
                    if (!dragState || moveLock || !canMoveCurrentSide()) return;
                    const sourceSquare = boardSquares[dragState.fromRow * 8 + dragState.fromCol];
                    const moved = applyPieceMove(sourceSquare, square);
                    clearSelection();
                    dragState = null;
                    if (moved) finishHumanTurn();
                }});
            }});

            document.querySelectorAll('.piece').forEach((piece) => {{
                const pieceColorName = pieceColor(piece.dataset.piece);
                piece.setAttribute('draggable', gameMode === 'bot' && pieceColorName === 'white' && currentTurn === 'white');

                piece.addEventListener('dragstart', (event) => {{
                    if (moveLock || !canMoveCurrentSide() || pieceColor(piece.dataset.piece) !== currentTurn) {{
                        event.preventDefault();
                        return;
                    }}
                    const square = piece.closest('.square');
                    const sourcePiece = square.querySelector('.piece');
                    if (!sourcePiece || pieceColor(sourcePiece.dataset.piece) !== 'white') {{
                        event.preventDefault();
                        return;
                    }}
                    dragState = {{ fromRow: Number(square.dataset.row), fromCol: Number(square.dataset.col) }};
                    markValidTargets(square);
                    event.dataTransfer.effectAllowed = 'move';
                    event.dataTransfer.setData('text/plain', square.dataset.coord);
                    const pieceBounds = piece.getBoundingClientRect();
                    event.dataTransfer.setDragImage(
                        piece,
                        pieceBounds.width / 2,
                        pieceBounds.height / 2
                    );
                }});

                piece.addEventListener('dragend', () => {{
                    dragState = null;
                    boardSquares.forEach((item) => item.classList.remove('valid-drop'));
                }});
            }});

            document.querySelectorAll('.difficulty-btn').forEach((button) => {{
                button.classList.toggle('active', button.dataset.difficulty === botDifficulty);
                button.addEventListener('click', () => {{
                    botDifficulty = button.dataset.difficulty;
                    sessionStorage.setItem('chessBotDifficulty', botDifficulty);
                    document.querySelectorAll('.difficulty-btn').forEach((btn) => btn.classList.toggle('active', btn === button));
                }});
            }});

            document.getElementById('reset-game').addEventListener('click', () => location.reload());

            if (!['0', '1', '3', '10'].includes(selectedTimeControl)) selectedTimeControl = '0';
            botTimeControlSelect.value = selectedTimeControl;
            botTimeControlSelect.disabled = gameMode !== 'bot';
            clockDisplay.hidden = gameMode !== 'bot';
            startClock();
            disableBotDragControls();
            updateStatusText();
        </script>
    </body>
    </html>
    """


def _open_game_url(game_url):
    try:
        if webbrowser.open_new_tab(game_url):
            return True
    except Exception:
        pass

    startfile = getattr(os, 'startfile', None)
    if callable(startfile):
        try:
            startfile(game_url)
            return True
        except OSError:
            pass

    print(f"Could not open the browser automatically. Open this link: {game_url}")
    return False


def _configured_server_port():
    return int(os.environ.get('PORT', '8080'))


def launch_server(theme='classic'):
    class ChessRequestHandler(BaseHTTPRequestHandler):
        def _send_html(self, page, status=200, headers=()):
            body = page.encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Connection', 'close')
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            request_path = urlsplit(self.path).path
            if request_path.startswith('/assets/'):
                filename = os.path.basename(unquote(request_path))
                filepath = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'assets', filename)
                if not os.path.isfile(filepath):
                    self.send_error(404)
                    return
                with open(filepath, 'rb') as asset_file:
                    body = asset_file.read()
                self.send_response(200)
                self.send_header('Content-Type', 'image/svg+xml')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Connection', 'close')
                self.end_headers()
                self.wfile.write(body)
                return

            if request_path == '/':
                page = get_web_page(theme).split('\r\n\r\n', 1)[1]
                self._send_html(page)
                return
            self.send_error(404)

        def do_POST(self):
            self.send_error(405)

        def log_message(self, format, *args):
            return

    port = _configured_server_port()
    server = ThreadingHTTPServer(('0.0.0.0', port), ChessRequestHandler)

    print(f"\nChess app running on port {port} ({theme} board)")
    if 'PORT' not in os.environ:
        print(f"Local URL: http://127.0.0.1:{port}")
        _open_game_url(f'http://127.0.0.1:{port}')

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
