"""End-to-end test - 2 complete cycles"""
import pytest
from equity_trader.main import main
from equity_trader.database.db import SQLiteDatabase

@pytest.mark.integration
def test_two_complete_cycles_end_to_end(temp_db):
    # Run main with mocked CLI
    from unittest.mock import patch, Mock
    with patch('argparse.ArgumentParser.parse_args') as mock_args:
        mock_args.return_value = Mock(config='A', mode='demo', single_cycle=True)
        
        # First cycle
        from equity_trader.main import main
        main()
        
        # Second cycle  
        main()
        
        db = SQLiteDatabase(':memory:')
        cycles = db.get_recent_cycles('A')
        assert len(cycles) == 2
        assert cycles[0]['ticker'] != cycles[1]['ticker']  # Rotation
