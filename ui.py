import random
import sys

import pygame

from game_logic import (
    LEVELS,
    ai_easy_move,
    ai_hard_move,
    apply_move,
    fresh_state,
    is_stuck,
    legal_moves,
    other_side,
    point_in_polygon,
)

# ----------------------------------------------------------------------
# Colors (ported from the original CSS custom properties)
# ----------------------------------------------------------------------
BG = (6, 10, 20)
PANEL = (15, 22, 38)
PANEL_2 = (18, 27, 48)
BORDER = (30, 41, 68)
TEXT = (231, 236, 247)
TEXT_DIM = (133, 146, 173)
TEXT_DIMMER = (87, 97, 122)

PLAYER_COLOR = (79, 216, 196)
RIVAL_COLOR = (255, 149, 82)
WRECK_COLOR = (185, 140, 255)
CRYSTAL_COLOR = (255, 93, 162)
HAZARD_COLOR = (255, 93, 93)
COLLAPSED_FILL = (32, 20, 28)
COLLAPSED_BORDER = (74, 32, 48)
GOOD = (99, 230, 163)
DANGER = (255, 93, 93)
CELL_FILL = (11, 17, 32)

# ----------------------------------------------------------------------
# Layout
# ----------------------------------------------------------------------
WIDTH, HEIGHT = 1000, 730
MAP_PANEL = pygame.Rect(20, 100, 660, 560)
SIDE_PANEL = pygame.Rect(700, 100, 280, 560)


class Button:
    def __init__(self, rect, label, primary=False):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.primary = primary
        self.active = False

    def draw(self, surf, font):
        hovered = self.rect.collidepoint(pygame.mouse.get_pos())
        border = PLAYER_COLOR if (self.active or self.primary or hovered) else BORDER
        fill = PANEL_2
        if self.primary:
            fill = (26, 46, 42)
        elif self.active:
            fill = (20, 40, 38)
        pygame.draw.rect(surf, fill, self.rect, border_radius=6)
        pygame.draw.rect(surf, border, self.rect, width=1, border_radius=6)
        color = PLAYER_COLOR if (self.active or self.primary or hovered) else TEXT
        txt = font.render(self.label, True, color)
        surf.blit(txt, txt.get_rect(center=self.rect.center))

    def clicked(self, pos):
        return self.rect.collidepoint(pos)


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Stellar Salvage")
        self.clock = pygame.time.Clock()

        self.font_title = pygame.font.SysFont("arial", 26, bold=True)
        self.font_sub = pygame.font.SysFont("arial", 13)
        self.font = pygame.font.SysFont("arial", 13)
        self.font_small = pygame.font.SysFont("arial", 11)
        self.font_tiny = pygame.font.SysFont("consolas", 10)
        self.font_bank = pygame.font.SysFont("arial", 20, bold=True)
        self.font_hex_label = pygame.font.SysFont("arial", 11, bold=True)

        self.difficulty = "hard"
        self.level = "medium"

        # row 1: rival difficulty
        self.btn_easy = Button((560, 14, 90, 28), "Easy")
        self.btn_hard = Button((656, 14, 90, 28), "Hard")
        # row 2: board size ("levels")
        self.btn_small = Button((560, 48, 90, 28), "Small")
        self.btn_medium = Button((656, 48, 90, 28), "Medium")
        self.btn_large = Button((752, 48, 90, 28), "Large")
        # spans both rows
        self.btn_new = Button((860, 14, 120, 62), "\u21bb New Game", primary=True)

        self.start_new_game()

    # ---------------- game lifecycle ----------------

    def start_new_game(self):
        # seed=None -> a genuinely fresh random board every time
        # center the hex grid on the actual map panel, not a hardcoded point,
        # so the board never overflows into the header or side panel
        self.state = fresh_state(self.difficulty, self.level, seed=None, center=MAP_PANEL.center)
        self.log = [("sys", "Salvage run begins. You move first.")]
        self.ai_thinking = False
        self.ai_wait_until = 0
        self.game_over_info = None
        self.stranded_logged = {"player": False, "ai": False}
        self.proceed("player")

    def add_log(self, who, text):
        self.log.append((who, text))

    def end_run(self):
        self.state["over"] = True
        yb, ab = self.state["player_banked"], self.state["ai_banked"]
        self.add_log("sys", "Both ships are out of open sectors. Salvage run ends.")
        if yb == ab:
            title = "Tied salvage — both ships stranded"
        elif yb > ab:
            title = "You win — higher salvage tally"
        else:
            title = "Rival wins — higher salvage tally"
        body = f"Neither ship has an open sector left. Final salvage — You: {yb}  \u00b7  Rival: {ab}"
        self.game_over_info = (title, body)

    def proceed(self, mover):
        """It's `mover`'s turn. Either let them act, skip their turn if
        they're stranded (handing play to the other side), or end the run
        if both sides are stranded at once."""
        if is_stuck(self.state, mover):
            opp = other_side(mover)
            if is_stuck(self.state, opp):
                self.end_run()
                return
            if not self.stranded_logged[mover]:
                name = "Rival" if mover == "ai" else "You"
                self.add_log("sys", f"{name} have no open sectors — turn skipped.")
                self.stranded_logged[mover] = True
            self.proceed(opp)
            return
        if mover == "ai":
            self.ai_thinking = True
            self.ai_wait_until = pygame.time.get_ticks() + 500
        # else: it's the player's turn — just wait for a click.

    @staticmethod
    def move_result_text(gained):
        if gained > 0:
            return f" — banked {gained} salvage."
        if gained < 0:
            return f" — lost {abs(gained)} salvage to a wormhole!"
        return "."

    def player_move(self, to_key):
        if self.state["over"] or self.ai_thinking:
            return
        moves = legal_moves(self.state, "player")
        if to_key not in moves:
            return
        gained = apply_move(self.state, "player", to_key)
        self.add_log("you", f"You moved to {to_key}{self.move_result_text(gained)}")
        self.proceed("ai")

    def run_ai_turn(self):
        if self.state["difficulty"] == "hard":
            to, note = ai_hard_move(self.state)
        else:
            to, note = ai_easy_move(self.state)
        gained = apply_move(self.state, "ai", to)
        line = f"Rival moved to {to}{self.move_result_text(gained)}"
        if note:
            line += f" ({note})"
        self.add_log("rival", line)
        self.ai_thinking = False
        self.proceed("player")

    # ---------------- input ----------------

    def handle_click(self, pos):
        if self.game_over_info is not None:
            return
        if self.btn_new.clicked(pos):
            self.start_new_game()
            return
        if self.btn_easy.clicked(pos) and self.difficulty != "easy":
            self.difficulty = "easy"
            self.start_new_game()
            return
        if self.btn_hard.clicked(pos) and self.difficulty != "hard":
            self.difficulty = "hard"
            self.start_new_game()
            return
        for btn, level in ((self.btn_small, "small"), (self.btn_medium, "medium"), (self.btn_large, "large")):
            if btn.clicked(pos) and self.level != level:
                self.level = level
                self.start_new_game()
                return

        if self.state["over"] or self.ai_thinking:
            return
        grid = self.state["grid"]
        moves = set(legal_moves(self.state, "player"))
        for c in grid.cells:
            if c not in moves:
                continue
            cx, cy = grid.pixel(*c)
            poly = grid.hex_points(cx, cy)
            if point_in_polygon(pos, poly):
                self.player_move(c)
                return

    def handle_overlay_click(self, pos):
        replay_rect = pygame.Rect(WIDTH // 2 - 90, HEIGHT // 2 + 60, 180, 40)
        if replay_rect.collidepoint(pos):
            self.start_new_game()

    # ---------------- rendering ----------------

    def draw_header(self):
        title = self.font_title.render("STELLAR ", True, TEXT)
        title2 = self.font_title.render("SALVAGE", True, PLAYER_COLOR)
        self.screen.blit(title, (20, 14))
        self.screen.blit(title2, (20 + title.get_width(), 14))
        sub = self.font_sub.render(
            "The wreck collapses behind you. Wormholes bite back. Get trapped and you sit out.",
            True, TEXT_DIM,
        )
        self.screen.blit(sub, (20, 44))
        level_label = LEVELS[self.level][2]
        board_txt = self.font_small.render(
            f"Board: {level_label}  \u00b7  Rival: {self.difficulty.title()}", True, TEXT_DIMMER
        )
        self.screen.blit(board_txt, (20, 68))

        self.btn_easy.active = self.difficulty == "easy"
        self.btn_hard.active = self.difficulty == "hard"
        self.btn_small.active = self.level == "small"
        self.btn_medium.active = self.level == "medium"
        self.btn_large.active = self.level == "large"
        for btn in (self.btn_easy, self.btn_hard, self.btn_small, self.btn_medium, self.btn_large, self.btn_new):
            btn.draw(self.screen, self.font_small)
        pygame.draw.line(self.screen, BORDER, (20, 92), (WIDTH - 20, 92), 1)

    def draw_map_panel(self):
        pygame.draw.rect(self.screen, PANEL, MAP_PANEL, border_radius=12)
        pygame.draw.rect(self.screen, BORDER, MAP_PANEL, width=1, border_radius=12)

        grid = self.state["grid"]
        can_move = not self.state["over"] and not self.ai_thinking
        move_targets = set(legal_moves(self.state, "player")) if can_move else set()

        for c in grid.cells:
            cx, cy = grid.pixel(*c)
            poly = grid.hex_points(cx, cy)
            collapsed = c in self.state["collapsed"]
            val = self.state["values"].get(c, 0)
            fill = CELL_FILL
            border = BORDER
            width = 1

            if collapsed:
                fill, border = COLLAPSED_FILL, COLLAPSED_BORDER
            elif c == grid.player_start and c != self.state["player_pos"]:
                fill, border = (14, 34, 32), (40, 90, 84)
            elif c == grid.ai_start and c != self.state["ai_pos"]:
                fill, border = (36, 26, 16), (90, 62, 40)
            elif val < 0:
                fill, border = (46, 20, 20), HAZARD_COLOR
            elif val > 0:
                if val >= 4:
                    fill, border = (40, 20, 32), CRYSTAL_COLOR
                else:
                    fill, border = (32, 26, 46), WRECK_COLOR

            selectable = c in move_targets
            if selectable:
                width, border = 3, PLAYER_COLOR

            pygame.draw.polygon(self.screen, fill, poly)
            pygame.draw.polygon(self.screen, border, poly, width=width)

            if not collapsed and val != 0:
                if val < 0:
                    label_color, tag = HAZARD_COLOR, "H" + str(val)
                elif val >= 4:
                    label_color, tag = CRYSTAL_COLOR, "C" + str(val)
                else:
                    label_color, tag = WRECK_COLOR, "W" + str(val)
                txt = self.font_hex_label.render(tag, True, label_color)
                self.screen.blit(txt, txt.get_rect(center=(cx, cy)))

        # ships
        yx, yy = grid.pixel(*self.state["player_pos"])
        rx, ry = grid.pixel(*self.state["ai_pos"])
        pygame.draw.circle(self.screen, PLAYER_COLOR, (int(yx), int(yy)), 11)
        yl = self.font.render("Y", True, (4, 17, 13))
        self.screen.blit(yl, yl.get_rect(center=(yx, yy)))
        pygame.draw.circle(self.screen, RIVAL_COLOR, (int(rx), int(ry)), 11)
        rl = self.font.render("R", True, (42, 16, 0))
        self.screen.blit(rl, rl.get_rect(center=(rx, ry)))

        self.draw_legend()

    def draw_legend(self):
        items = [
            (PLAYER_COLOR, "Your ship"),
            (RIVAL_COLOR, "Rival ship"),
            (WRECK_COLOR, "Wreck (W)"),
            (CRYSTAL_COLOR, "High-value crystal (C)"),
            (HAZARD_COLOR, "Wormhole (H) — costs salvage"),
            (COLLAPSED_BORDER, "Collapsed — impassable"),
        ]
        # lay items out left-to-right, wrapping to a new row instead of
        # running off the panel/window edge when the labels don't fit
        max_width = MAP_PANEL.width - 32
        rendered = [(color, self.font_small.render(label, True, TEXT_DIM)) for color, label in items]
        rows, row, row_w = [], [], 0
        for color, txt in rendered:
            item_w = 14 + txt.get_width() + 14
            if row and row_w + item_w > max_width:
                rows.append(row)
                row, row_w = [], 0
            row.append((color, txt, item_w))
            row_w += item_w
        if row:
            rows.append(row)

        row_h = 18
        y = MAP_PANEL.bottom - 12 - row_h * len(rows)
        for row in rows:
            x = MAP_PANEL.left + 16
            for color, txt, item_w in row:
                pygame.draw.rect(self.screen, color, (x, y + 3, 9, 9), border_radius=2)
                self.screen.blit(txt, (x + 14, y))
                x += item_w
            y += row_h

    def draw_side_panel(self):
        card_h = 56
        you_card = pygame.Rect(SIDE_PANEL.x, SIDE_PANEL.y, SIDE_PANEL.width, card_h)
        ai_card = pygame.Rect(SIDE_PANEL.x, SIDE_PANEL.y + card_h + 10, SIDE_PANEL.width, card_h)

        for rect, name, color, banked, moves in (
            (you_card, "YOU", PLAYER_COLOR, self.state["player_banked"], len(legal_moves(self.state, "player"))),
            (ai_card, "RIVAL", RIVAL_COLOR, self.state["ai_banked"], len(legal_moves(self.state, "ai"))),
        ):
            pygame.draw.rect(self.screen, PANEL_2, rect, border_radius=10)
            pygame.draw.rect(self.screen, color, rect, width=1, border_radius=10)
            pygame.draw.circle(self.screen, color, (rect.x + 18, rect.y + 17), 4)
            name_txt = self.font.render(name, True, color)
            self.screen.blit(name_txt, (rect.x + 28, rect.y + 10))
            path_txt = self.font_small.render(f"{moves} open path{'s' if moves != 1 else ''}", True, TEXT_DIM)
            self.screen.blit(path_txt, path_txt.get_rect(topright=(rect.right - 14, rect.y + 30)))
            bank_color = TEXT if banked >= 0 else HAZARD_COLOR
            bank_txt = self.font_bank.render(str(banked), True, bank_color)
            self.screen.blit(bank_txt, bank_txt.get_rect(topright=(rect.right - 14, rect.y + 10)))

        status_y = ai_card.bottom + 14
        if self.state["over"]:
            status, color = "Salvage run complete.", TEXT_DIM
        elif self.ai_thinking:
            status, color = "Rival is searching the game tree\u2026", RIVAL_COLOR
        else:
            status, color = "Click a highlighted sector to move.", TEXT_DIM
        status_txt = self.font_small.render(status, True, color)
        self.screen.blit(status_txt, status_txt.get_rect(centerx=SIDE_PANEL.centerx, top=status_y))

        log_rect = pygame.Rect(SIDE_PANEL.x, status_y + 30, SIDE_PANEL.width, SIDE_PANEL.bottom - (status_y + 30))
        pygame.draw.rect(self.screen, (8, 12, 23), log_rect, border_radius=8)
        pygame.draw.rect(self.screen, BORDER, log_rect, width=1, border_radius=8)

        colors = {"you": PLAYER_COLOR, "rival": RIVAL_COLOR, "sys": TEXT_DIMMER}
        line_h = 16
        max_lines = log_rect.height // line_h
        visible = self.log[-max_lines:]
        cy = log_rect.y + 8
        clip = self.screen.get_clip()
        self.screen.set_clip(log_rect)
        for who, text in visible:
            wrapped = self.wrap_text(text, self.font_tiny, log_rect.width - 16)
            for line in wrapped:
                txt = self.font_tiny.render(line, True, colors.get(who, TEXT_DIM))
                self.screen.blit(txt, (log_rect.x + 8, cy))
                cy += line_h
        self.screen.set_clip(clip)

    def wrap_text(self, text, font, max_width):
        words = text.split(" ")
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if font.size(trial)[0] <= max_width:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines or [""]

    def draw_overlay(self):
        if self.game_over_info is None:
            return
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 5, 11, 217))
        self.screen.blit(overlay, (0, 0))

        card = pygame.Rect(0, 0, 420, 220)
        card.center = (WIDTH // 2, HEIGHT // 2)
        pygame.draw.rect(self.screen, PANEL, card, border_radius=14)
        pygame.draw.rect(self.screen, PLAYER_COLOR, card, width=1, border_radius=14)

        title, body = self.game_over_info
        title_txt = self.font_title.render(title, True, TEXT)
        if title_txt.get_width() > card.width - 40:
            f = pygame.font.SysFont("arial", 19, bold=True)
            title_txt = f.render(title, True, TEXT)
        self.screen.blit(title_txt, title_txt.get_rect(centerx=card.centerx, top=card.top + 24))

        for i, line in enumerate(self.wrap_text(body, self.font_small, card.width - 50)):
            body_txt = self.font_small.render(line, True, TEXT_DIM)
            self.screen.blit(body_txt, body_txt.get_rect(centerx=card.centerx, top=card.top + 70 + i * 18))

        replay_rect = pygame.Rect(WIDTH // 2 - 90, card.bottom - 56, 180, 40)
        hovered = replay_rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, (26, 46, 42), replay_rect, border_radius=6)
        pygame.draw.rect(self.screen, PLAYER_COLOR, replay_rect, width=1, border_radius=6)
        replay_txt = self.font_small.render("Play Again", True, PLAYER_COLOR if hovered else TEXT)
        self.screen.blit(replay_txt, replay_txt.get_rect(center=replay_rect.center))

    # ---------------- main loop ----------------

    def run(self):
        star_surf = pygame.Surface((WIDTH, HEIGHT))
        star_surf.fill(BG)
        random.seed(7)
        for _ in range(90):
            x = random.randint(0, WIDTH)
            y = random.randint(0, HEIGHT)
            pygame.draw.circle(star_surf, (60, 68, 90), (x, y), 1)
        random.seed()

        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.game_over_info is not None:
                        self.handle_overlay_click(event.pos)
                    else:
                        self.handle_click(event.pos)
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()

            if self.ai_thinking and not self.state["over"] and pygame.time.get_ticks() >= self.ai_wait_until:
                self.run_ai_turn()

            self.screen.blit(star_surf, (0, 0))
            self.draw_header()
            self.draw_map_panel()
            self.draw_side_panel()
            self.draw_overlay()

            pygame.display.flip()
            self.clock.tick(60)