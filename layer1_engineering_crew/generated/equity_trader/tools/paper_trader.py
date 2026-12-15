"""PaperTrader per Sangram's API contract - deterministic, persistent"""
import logging
from typing import Dict, Any
from ..database.db import SQLiteDatabase
from ..graph.state import ExecutionResult

logger = logging.getLogger(__name__)

SECTORS = {
    'AAPL': 'Big Tech', 'MSFT': 'Big Tech', 'GOOGL': 'Big Tech', 'AMZN': 'Big Tech', 'NVDA': 'Big Tech',
    'TSLA': 'EV', 'RIVN': 'EV', 'LCID': 'EV'
}

class PaperTrader:
    def __init__(self, config_name: str, db: SQLiteDatabase, starting_capital: float = 100000.0):
        self.config_name = config_name
        self.db = db
        self.state = db.load_portfolio_state(config_name)
        if self.state is None:
            self.state = {
                'cash': starting_capital,
                'positions': {},
                'total_value': starting_capital,
                'cycle_counter': 0,
                'sector_exposures': {}
            }
            db.save_portfolio_state(config_name, self.state)
        self._update_total_value()
        logger.info(f"PaperTrader initialized for {config_name}: ${self.state['total_value']:.2f}")
    
    def _update_total_value(self):
        positions_value = sum(
            data['quantity'] * data['avg_price']
            for ticker, data in self.state['positions'].items()
            if data.get('quantity', 0) > 0
        )
        self.state['total_value'] = self.state['cash'] + positions_value
    
    def _get_current_price(self, ticker: str) -> float:
        """Mock current price - in production would fetch live"""
        PRICES = {'AAPL': 175.20, 'MSFT': 420.15, 'GOOGL': 165.80, 'AMZN': 185.45, 
                 'NVDA': 125.30, 'TSLA': 245.75, 'RIVN': 15.20, 'LCID': 2.85}
        return PRICES.get(ticker, 100.0)
    
    def _update_sector_exposures(self):
        exposures = {}
        for ticker, data in self.state['positions'].items():
            if data['quantity'] > 0:
                sector = SECTORS.get(ticker, 'Unknown')
                value = data['quantity'] * self._get_current_price(ticker)
                exposures[sector] = exposures.get(sector, 0) + value
        total = self.state['total_value']
        self.state['sector_exposures'] = {k: v/total for k, v in exposures.items()}
    
    def buy(self, ticker: str, quantity: int, price: float, cycle_id: str) -> ExecutionResult:
        cost = quantity * price
        if self.state['cash'] < cost:
            raise ValueError(f"Insufficient cash: ${self.state['cash']:.2f} < ${cost:.2f}")
        
        self.state['cash'] -= cost
        
        if ticker in self.state['positions']:
            self.state['positions'][ticker]['quantity'] += quantity
            self.state['positions'][ticker]['avg_price'] = (
                (self.state['positions'][ticker]['avg_price'] * self.state['positions'][ticker]['quantity'] + cost) /
                self.state['positions'][ticker]['quantity']
            )
        else:
            self.state['positions'][ticker] = {'quantity': quantity, 'avg_price': price}
        
        self._update_total_value()
        self._update_sector_exposures()
        self.db.save_portfolio_state(self.config_name, self.state)
        
        result = ExecutionResult(
            action="BUY", ticker=ticker, quantity=quantity, price=price,
            total_value=cost, new_portfolio_value=self.state['total_value']
        )
        self.db.save_trade(self.config_name, cycle_id, result.dict())
        logger.info(f"BUY {quantity} {ticker} @ ${price:.2f} = ${cost:.2f}")
        return result
    
    def sell(self, ticker: str, quantity: int, price: float, cycle_id: str) -> ExecutionResult:
        if ticker not in self.state['positions'] or self.state['positions'][ticker]['quantity'] < quantity:
            raise ValueError(f"Insufficient {ticker} shares")
        
        proceeds = quantity * price
        self.state['cash'] += proceeds
        self.state['positions'][ticker]['quantity'] -= quantity
        
        if self.state['positions'][ticker]['quantity'] <= 0:
            del self.state['positions'][ticker]
        
        self._update_total_value()
        self._update_sector_exposures()
        self.db.save_portfolio_state(self.config_name, self.state)
        
        result = ExecutionResult(
            action="SELL", ticker=ticker, quantity=quantity, price=price,
            total_value=proceeds, new_portfolio_value=self.state['total_value']
        )
        self.db.save_trade(self.config_name, cycle_id, result.dict())
        logger.info(f"SELL {quantity} {ticker} @ ${price:.2f} = ${proceeds:.2f}")
        return result
    
    def get_portfolio_value(self) -> float:
        return self.state['total_value']
    
    def get_current_positions_pct(self, ticker: str) -> float:
        if ticker not in self.state['positions']:
            return 0.0
        value = self.state['positions'][ticker]['quantity'] * self._get_current_price(ticker)
        return value / self.state['total_value']
    
    def get_sector_exposure_pct(self, sector: str) -> float:
        return self.state['sector_exposures'].get(sector, 0.0)
    
    def get_cash_ratio(self) -> float:
        return self.state['cash'] / self.state['total_value']
    
    def get_portfolio_snapshot(self, cycle_id: str) -> Dict[str, Any]:
        snapshot = {
            'cash': self.state['cash'],
            'positions': self.state['positions'],
            'total_value': self.state['total_value'],
            'sector_exposures': self.state['sector_exposures']
        }
        self.db.save_portfolio_snapshot(self.config_name, cycle_id, snapshot)
        return snapshot
