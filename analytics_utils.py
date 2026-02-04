import pandas as pd
from datetime import datetime

class AnalyticsProcessor:
    def __init__(self, trades):
        """
        Initialize with Zerodha tradebook data.
        trades is a list of dictionaries as returned by kite.trades()
        """
        self.trades_raw = trades
        self.df = pd.DataFrame(trades)
        if not self.df.empty:
            self.df['fill_timestamp'] = pd.to_datetime(self.df['fill_timestamp'])
            self.df.sort_values('fill_timestamp', inplace=True)

        self.closed_trades = self._pair_trades()
        self.metrics = self.calculate_metrics()
        self.time_series = self.get_time_series_data()

    def get_time_series_data(self):
        """
        Generate time-series data for Equity Curve and Daily P&L charts.
        """
        if not self.closed_trades:
            return {'equity_curve': [], 'daily_pnl': []}

        df_closed = pd.DataFrame(self.closed_trades)
        df_closed.sort_values('exit_time', inplace=True)

        # Equity Curve
        df_closed['cumulative_pnl'] = df_closed['pnl'].cumsum()
        equity_curve = [
            {'ts': row['exit_time'].isoformat(), 'pnl': float(row['cumulative_pnl'])}
            for _, row in df_closed.iterrows()
        ]

        # Daily P&L
        df_closed['date'] = df_closed['exit_time'].dt.date
        daily_pnl_df = df_closed.groupby('date')['pnl'].sum().reset_index()
        daily_pnl = [
            {'date': row['date'].isoformat(), 'pnl': float(row['pnl'])}
            for _, row in daily_pnl_df.iterrows()
        ]

        return {
            'equity_curve': equity_curve,
            'daily_pnl': daily_pnl
        }

    def calculate_metrics(self):
        """
        Calculate performance metrics from closed trades.
        """
        if not self.closed_trades:
            return {
                'net_pnl': 0.0,
                'win_rate': 0.0,
                'won_count': 0,
                'lost_count': 0,
                'total_trades': 0,
                'profit_factor': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'max_drawdown': 0.0
            }

        df_closed = pd.DataFrame(self.closed_trades)

        net_pnl = df_closed['pnl'].sum()
        won_df = df_closed[df_closed['pnl'] > 0]
        lost_df = df_closed[df_closed['pnl'] <= 0]

        won_count = len(won_df)
        lost_count = len(lost_df)
        total_trades = len(df_closed)

        win_rate = (won_count / total_trades) * 100 if total_trades > 0 else 0

        gross_profit = won_df['pnl'].sum()
        gross_loss = abs(lost_df['pnl'].sum())

        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')

        avg_win = won_df['pnl'].mean() if not won_df.empty else 0.0
        avg_loss = lost_df['pnl'].mean() if not lost_df.empty else 0.0

        # Calculate Max Drawdown from equity curve
        df_closed.sort_values('exit_time', inplace=True)
        equity_curve = df_closed['pnl'].cumsum()
        peak = equity_curve.expanding(min_periods=1).max()
        drawdown = peak - equity_curve
        max_drawdown = drawdown.max()

        return {
            'net_pnl': float(net_pnl),
            'win_rate': float(win_rate),
            'won_count': int(won_count),
            'lost_count': int(lost_count),
            'total_trades': int(total_trades),
            'profit_factor': float(profit_factor) if profit_factor != float('inf') else 'Infinity',
            'avg_win': float(avg_win),
            'avg_loss': float(avg_loss),
            'max_drawdown': float(max_drawdown)
        }

    def _pair_trades(self):
        """
        FIFO pairing logic to group fills into round-trip trades.
        """
        if self.df.empty:
            return []

        closed_trades = []
        inventory = {} # symbol -> list of {'qty': int, 'price': float, 'ts': timestamp}

        for _, row in self.df.iterrows():
            symbol = row['tradingsymbol']
            side = row['transaction_type']
            qty = int(row['quantity'])
            price = float(row['average_price'])
            ts = row['fill_timestamp']

            if symbol not in inventory:
                inventory[symbol] = []

            # Determine if this fill closes an existing position
            # We assume long if inventory has BUY fills, short if it has SELL fills
            if not inventory[symbol]:
                inventory[symbol].append({'qty': qty, 'price': price, 'ts': ts, 'side': side})
            else:
                first_fill = inventory[symbol][0]
                if first_fill['side'] == side:
                    # Same side, add to inventory
                    inventory[symbol].append({'qty': qty, 'price': price, 'ts': ts, 'side': side})
                else:
                    # Opposite side, close some or all of the inventory
                    remaining_qty = qty
                    while remaining_qty > 0 and inventory[symbol]:
                        open_fill = inventory[symbol][0]
                        if open_fill['qty'] <= remaining_qty:
                            # Full close of this open fill
                            closed_qty = open_fill['qty']
                            pnl = (price - open_fill['price']) * closed_qty if side == 'SELL' else (open_fill['price'] - price) * closed_qty
                            closed_trades.append({
                                'symbol': symbol,
                                'entry_time': open_fill['ts'],
                                'exit_time': ts,
                                'entry_price': open_fill['price'],
                                'exit_price': price,
                                'quantity': closed_qty,
                                'pnl': pnl,
                                'side': open_fill['side']
                            })
                            remaining_qty -= closed_qty
                            inventory[symbol].pop(0)
                        else:
                            # Partial close of this open fill
                            closed_qty = remaining_qty
                            pnl = (price - open_fill['price']) * closed_qty if side == 'SELL' else (open_fill['price'] - price) * closed_qty
                            closed_trades.append({
                                'symbol': symbol,
                                'entry_time': open_fill['ts'],
                                'exit_time': ts,
                                'entry_price': open_fill['price'],
                                'exit_price': price,
                                'quantity': closed_qty,
                                'pnl': pnl,
                                'side': open_fill['side']
                            })
                            open_fill['qty'] -= closed_qty
                            remaining_qty = 0

                    if remaining_qty > 0:
                        # This fill opened a new position in the opposite direction
                        inventory[symbol].append({'qty': remaining_qty, 'price': price, 'ts': ts, 'side': side})

        return closed_trades
