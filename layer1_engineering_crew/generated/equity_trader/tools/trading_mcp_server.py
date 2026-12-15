"""Trading MCP Server - 5 tools for agents"""
from typing import Optional
from pydantic import BaseModel
from ..tools.paper_trader import PaperTrader

class BuySharesInput(BaseModel):
    ticker: str
    quantity: int
    price: float

class SellSharesInput(BaseModel):
    ticker: str  
    quantity: int
    price: float

class TradingMCPServer:
    def __init__(self, trader: PaperTrader):
        self.trader = trader
    
    def buy_shares(self, input: BuySharesInput, cycle_id: str) -> dict:
        result = self.trader.buy(input.ticker, input.quantity, input.price, cycle_id)
        return {"success": True, "result": result.dict()}
    
    def sell_shares(self, input: SellSharesInput, cycle_id: str) -> dict:
        result = self.trader.sell(input.ticker, input.quantity, input.price, cycle_id)
        return {"success": True, "result": result.dict()}
    
    def get_balance(self) -> dict:
        return {
            "cash": self.trader.state['cash'],
            "total_value": self.trader.state['total_value']
        }
    
    def get_holdings(self) -> dict:
        return self.trader.state['positions']
    
    def get_portfolio_value(self) -> float:
        return self.trader.get_portfolio_value()
