import pygame
import sys
import pandas as pd
import yfinance as yf

class HorizontalLines:
    def __init__(self):
        self.line_y = 550

    def draw(self, pos):
        self.line_y = int(550 - (pos % 50))
        while self.line_y >= 0:
            pygame.draw.line(
                screen, (150, 150, 150), (0, self.line_y), (950, self.line_y)
            )
            self.line_y -= 50

    def draw_price(self, bottom_pos, font, price_start, px_per_price):
        # Choose a clean dollar step so labels don't overlap vertically
        raw_step = 60.0 / max(px_per_price, 1e-6)
        magnitude = 10 ** int(f"{raw_step:.0e}".split("e")[1]) if raw_step >= 1 else 0.1
        nice_steps = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 25, 50, 100]
        price_step = max(raw_step, 0.01)
        for s in nice_steps:
            if s >= raw_step:
                price_step = s
                break

        # Find the lowest price visible near bottom_pos (screen y = 550)
        # Note: candle y = 550 - (price - price_start) * px_per_price - top_pos
        # So world_y at bottom of screen is bottom_pos
        min_visible_price = price_start + (550 - bottom_pos) / px_per_price
        first_price = (int(min_visible_price / price_step)) * price_step

        current_price = first_price
        while True:
            # Convert price back to screen y (accounting for top_pos via bottom_pos = top_pos + 550)
            screen_y = int(round(550 - (current_price - price_start) * px_per_price - (bottom_pos - 550)))
            if screen_y < -20:
                break
            if 0 <= screen_y <= 550:
                pygame.draw.line(
                    screen, (80, 80, 80), (0, screen_y), (950, screen_y)
                )
                label = font.render(f"${current_price:.2f}", True, (255, 255, 255))
                rect = label.get_rect(midleft=(955, screen_y))
                screen.blit(label, rect)
            current_price += price_step



class VerticalLines():
    def __init__(self):
        self.line_x = 950

    def draw(self, pos):
        self.line_x = 950 - (pos % 50)
        #day = (pos - (pos % 50)) / 10
        #print(self.line_x)
        while self.line_x >= 0:
            pygame.draw.line(screen, (150, 150, 150), (self.line_x, 0), (self.line_x, 560))
            self.line_x -= 50
            # text_surface = font.render(str(int(day-5)), True, (255, 255, 255))
            # text_rect = text_surface.get_rect(center=(self.line_x, 575))
            # screen.blit(text_surface, text_rect)
            # day -= 5
        #print(self.line_number)
        #print(day)

    def draw_days(self, pos, font):
        self.line_x = 950 - (pos % 50)
        day = (pos - (pos % 50)) / 10
        while self.line_x >= 0:
            text_surface = font.render(str(int(day)), True, (255, 255, 255))
            text_rect = text_surface.get_rect(center=(self.line_x, 575))
            screen.blit(text_surface, text_rect)
            day -= 5
            self.line_x -= 50








def draw_mouse_lines(
    pos,
    bottom_pos,
    right_pos,
    left_pos,
    top_pos,
    price_start=0.0,
    px_per_price=5.0,
    interval="1d",
):
    x, y = map(int, pos)
    if x > 950 or y > 550:
        return

    pygame.draw.line(screen, (255, 255, 255), (x, 0), (x, 550))
    pygame.draw.line(screen, (255, 255, 255), (0, y), (950, y))

    amount = interval[:-1]
    unit_char = interval[-1]

    world_x = x + left_pos
    bar_index = world_x / 10.0

    # Account for vertical pan (top_pos) and zoom (px_per_price)
    price = price_start + ((550 - (y + top_pos)) / max(px_per_price, 1e-6))

    if unit_char == "m":
        unit_label = "minute"
    elif unit_char == "h":
        unit_label = "hour"
    elif unit_char == "k":
        unit_label = "week"
    else:
        unit_label = "Day"

    text_surface = font.render(
        f"{amount}{unit_label}: {bar_index:.1f}, Price: ${price:.2f}",
        True,
        (255, 255, 255),
    )
    text_rect = text_surface.get_rect(
        bottomleft=(int(min(x + 10, 780)), int(max(y - 10, 20)))
    )
    screen.blit(text_surface, text_rect)

def build_candles(df, y_zoom, bottom_y=550, right_x=950):
    clean_df = df.dropna(subset=["Open", "High", "Low", "Close"])
    max_high = float(clean_df["High"].max())

    price_start = 0.0
    top_padding = max(max_high * 0.1, 1e-6)
    usable_range = max_high + top_padding

    price_increase = 1.0
    #print(f"y zoom:{y_zoom}, usable range:{usable_range}")
    price_y_increase = (500.0 / usable_range) * y_zoom
    px_per_price = price_y_increase / price_increase

    candles = []
    for day, (_, row) in enumerate(clean_df.iterrows()):
        open_price = float(row["Open"])
        high_price = float(row["High"])
        low_price = float(row["Low"])
        close_price = float(row["Close"])

        if open_price > close_price:
            state = "falling"
        elif open_price < close_price:
            state = "rising"
        else:
            state = "neutral"

        candles.append(
            CandleStick(
                day,
                state,
                open_price,
                close_price,
                high_price,
                low_price,
                bottom_y=bottom_y,
                right_x=right_x,
                price_start=price_start,
                price_increase=price_increase,
                price_y_increase=price_y_increase,
            )
        )

    return candles, price_start, px_per_price

def zoom_level_to_multiplier(level, step=0.15):
    # level = 0 -> 1.0x; positive -> zoomed in vertically; negative -> zoomed out
    return max(0.25, min(50.0, 1.0 + (level * step)))

class Text():
    def __init__(self, x, y, font, text):
        self.font = font
        self.x = x
        self.y = y
        self.text = str(text)

    def draw(self):
        text_surface = self.font.render(self.text, True, (255, 255, 255))
        text_rect = text_surface.get_rect(center=(self.x, self.y))
        screen.blit(text_surface, text_rect)

class TextInput:

  def __init__(
      self,
      x,
      y,
      w,
      h,
      font,
      initial_value=1,
      active_color=(0, 120, 215),
      inactive_color=(150, 150, 150),
      bg_color=(255, 255, 255),
      text_color=(0, 0, 0),
  ):
    self.rect = pygame.Rect(x, y, w, h)
    self.active_color = active_color
    self.inactive_color = inactive_color
    self.color = inactive_color
    self.bg_color = bg_color
    self.text_color = text_color

    self.text = str(initial_value)
    self.saved_value = initial_value

    self.font = font
    self.active = False
    self.txt_surface = self.font.render(self.text, True, self.text_color)

  def save_input(self):
    """Commits the typed text to the saved_value variable."""
    if self.text == "":
      self.saved_value = 0
    else:
      self.saved_value = int(self.text)
    print(f"Value Saved (via Enter): {self.saved_value}")

  def handle_event(self, event):
      if event.type == pygame.MOUSEBUTTONDOWN:
          if self.rect.collidepoint(event.pos):
              self.active = True
          else:
              if self.active:
                  # Discard uncommitted typing and reset text to the last saved value
                  self.text = str(self.saved_value)
                  self.txt_surface = self.font.render(self.text, True, self.text_color)
              self.active = False

          self.color = self.active_color if self.active else self.inactive_color

      if event.type == pygame.KEYDOWN:
          if self.active:
              if event.key == pygame.K_RETURN:
                  if self.text == "":
                      self.text = str(self.saved_value)
                      self.txt_surface = self.font.render(self.text, True, self.text_color)
                      self.active = False
                      self.color = self.inactive_color
                  else:
                      value = int(self.text)
                      if 1 <= value <= 10000:
                          self.save_input()
                          self.active = False
                          self.color = self.inactive_color
                      else:
                          clamped = max(1, min(10000, value))
                          self.text = str(clamped)
                          self.save_input()
                          self.active = False
                          self.color = self.inactive_color

              elif event.key == pygame.K_BACKSPACE:
                  self.text = self.text[:-1]
              else:
                  if event.unicode.isdigit():
                      self.text += event.unicode

              # Re-render the text surface after changes
              self.txt_surface = self.font.render(self.text, True, self.text_color)

  def draw(self, screen):
    pygame.draw.rect(screen, self.bg_color, self.rect)
    screen.blit(
        self.txt_surface,
        (
            self.rect.x + 8,
            self.rect.y + (self.rect.h - self.txt_surface.get_height()) // 2,
        ),
    )
    border_width = 2 if self.active else 1
    pygame.draw.rect(screen, self.color, self.rect, border_width)



class CandleStick():
    def __init__(
        self,
        day: int,
        state: str,
        open_price: float,
        close_price: float,
        high_price: float,
        low_price: float,
        bottom_y: int = 550,
        right_x: int = 950,
        price_start: float = 0.0,
        price_increase: float = 10.0,
        price_y_increase: float = 50.0,
    ):
        self.state = state
        self.open_price = open_price
        self.close_price = close_price
        self.high_price = high_price
        self.low_price = low_price
        self.bottom_y = bottom_y
        self.right_x = right_x
        self.price_start = price_start
        self.price_increase = price_increase
        self.price_y_increase = price_y_increase
        self.day = day
        self.x = self.day * 10
        self.price_to_price_y_ratio = self.price_y_increase / self.price_increase
        self.high_price_y = (
            self.bottom_y
            - (self.high_price * self.price_to_price_y_ratio)
            + (self.price_start * self.price_to_price_y_ratio)
        )
        self.low_price_y = (
            self.bottom_y
            - (self.low_price * self.price_to_price_y_ratio)
            + (self.price_start * self.price_to_price_y_ratio)
        )
        self.open_price_y = (
            self.bottom_y
            - (self.open_price * self.price_to_price_y_ratio)
            + (self.price_start * self.price_to_price_y_ratio)
        )
        self.close_price_y = (
            self.bottom_y
            - (self.close_price * self.price_to_price_y_ratio)
            + (self.price_start * self.price_to_price_y_ratio)
        )
        self.rising_dif = self.close_price_y - self.open_price_y
        self.falling_dif = self.open_price_y - self.close_price_y
        if self.state == "rising":
            self.color = (0, 255, 0)
        elif state == "falling":
            self.color = (255, 0, 0)
        else:
            self.color = (255, 255, 255)

    def change_x(self, change):
        self.x += change

    def change_y(self, change):
        self.high_price_y += change
        self.low_price_y += change
        self.open_price_y += change
        self.close_price_y += change

    def draw(self):
        x = int(self.x)
        if self.state == "rising":
            self.candle = pygame.Rect(
                x - 5,
                int(self.close_price_y),
                10,
                int(round(self.falling_dif)),
            )
        else:
            self.candle = pygame.Rect(
                x - 5,
                int(self.open_price_y),
                10,
                int(round(self.rising_dif)),
            )

        pygame.draw.rect(screen, self.color, self.candle)
        pygame.draw.line(
            screen,
            self.color,
            (x, int(self.high_price_y)),
            (x, int(self.low_price_y)),
        )


if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((1000, 600))
    pygame.display.set_caption("Stock Predictor")
    font = pygame.font.Font(None, 25)
    bottom_bar = pygame.rect.Rect((0, 550), (1000, 50))
    side_bar = pygame.rect.Rect((950, 0), (50, 600))
    corner_square = pygame.rect.Rect((950, 550), (50, 50))
    left_pos = 0
    right_pos = 0
    bottom_pos = 0
    top_pos = 0
    vertical_lines = VerticalLines()
    horizontal_lines = HorizontalLines()
    share_count = TextInput(10, 10, 200, 50, font)
    days_predicted_txt = Text(65, 80, font, "days predicted")
    candle_stick_test = CandleStick(50, "falling", 75, 50, 80, 25)
    candle_stick_test2 = CandleStick(55, "falling", 75, 50, 80, 25)

    def_zoom = 5.0
    interval = "4h"
    ticker_symbol = "AAPL"
    df = yf.Ticker("AAPL").history(period="1y", interval=interval)
    y_zoom = def_zoom
    candle_sticks, chart_price_start, chart_px_per_price = build_candles(df, y_zoom)
    print(f"Initial y_zoom={y_zoom}, chart_px_per_price={chart_px_per_price:.2f}")
    dragging = False
    running = True

    # c = candle_sticks[len(candle_sticks) // 2]
    # print(
    #     f"open={c.open_price:.2f} (y={c.open_price_y:.1f}), close={c.close_price:.2f} (y={c.close_price_y:.1f}), high={c.high_price:.2f} (y={c.high_price_y:.1f}), low={c.low_price:.2f} (y={c.low_price_y:.1f})")
    while running:
        zoom_changed = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEWHEEL:
                mods = pygame.key.get_mods()
                if mods & pygame.KMOD_SHIFT:
                    # Hold Shift + scroll to pan horizontally
                    old_left = left_pos
                    if event.y > 0:
                        left_pos += 20
                    elif event.y < 0 and left_pos >= 20:
                        left_pos -= 20
                    dx_scroll = left_pos - old_left
                    if dx_scroll != 0:
                        for candle_stick in candle_sticks:
                            candle_stick.change_x(-dx_scroll)
                else:
                    # Normal scroll wheel zooms vertically
                    y_zoom *= 1.15 if event.y > 0 else (1 / 1.15)
                    y_zoom = max(0.25, min(50.0, y_zoom))
                    zoom_changed = True

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    y_zoom = def_zoom
                    zoom_changed = True

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    dragging = True

            if event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    dragging = False

            if event.type == pygame.MOUSEMOTION and dragging:
                _, _, right_click = pygame.mouse.get_pressed()
                drag_slow = 0.5 if right_click else 1

                dx, dy = event.rel
                move_x = -dx / drag_slow
                move_y = -dy / drag_slow

                # X cannot go below zero
                move_x = max(-left_pos, move_x)

                # Y cannot go above zero
                move_y = min(-top_pos, move_y)

                left_pos += move_x
                top_pos += move_y

                for candle_stick in candle_sticks:
                    candle_stick.change_x(-move_x)
                    candle_stick.change_y(-move_y)

            share_count.handle_event(event)

        if zoom_changed:
            candle_sticks, chart_price_start, chart_px_per_price = build_candles(
                df, y_zoom=y_zoom
            )
            for candle_stick in candle_sticks:
                candle_stick.change_x(-left_pos)
                candle_stick.change_y(-top_pos)

        right_pos = left_pos + 950
        bottom_pos = top_pos + 550

        chart_area = pygame.Rect(0, 0, 950, 550)

        screen.fill((0, 0, 0))
        pygame.draw.rect(screen, (50, 50, 50), bottom_bar)
        vertical_lines.draw_days(right_pos, font)
        vertical_lines.draw(right_pos)

        # Clip candlesticks and wicks strictly to the 950x550 chart area
        screen.set_clip(chart_area)
        for candle_stick in candle_sticks:
            candle_stick.draw()
        screen.set_clip(None)

        pygame.draw.rect(screen, (50, 50, 50), side_bar)
        horizontal_lines.draw_price(
            bottom_pos, font, chart_price_start, chart_px_per_price
        )

        draw_mouse_lines(
            pygame.mouse.get_pos(),
            bottom_pos,
            right_pos,
            left_pos,
            top_pos,
            price_start=chart_price_start,
            px_per_price=chart_px_per_price,
            interval=interval,
        )
        pygame.draw.rect(screen, (30, 30, 30), corner_square)
        share_count.draw(screen)
        days_predicted_txt.draw()
        pygame.display.flip()