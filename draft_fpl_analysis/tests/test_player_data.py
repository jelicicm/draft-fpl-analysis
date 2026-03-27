import pytest
from draft_fpl_analysis import analysis, fpldata, output


class TestPlayerData:
    """Test class for player_data functionality"""
    
    @pytest.fixture(scope="class")
    def player_info(self):
        """Fixture to get player data once for all tests"""
        return fpldata.player_data()
    
    def test_player_data_returns_list(self, player_info):
        """Test that player_data returns a list"""
        assert isinstance(player_info, dict)
        assert len(player_info) > 0
    
    def test_gw17_player_107_def_21_points(self, player_info):
        """Test GW17: player ID 107 is DEF with 21 points"""
        # Find player with ID 107
        player = player_info.get(str(107), None)
        
        assert player is not None, "Player with ID 107 not found"
        assert player['position'] == 'DEF', f"Expected position DEF, got {player['position']}"
        
        # Find GW17 performance (index 16 for GW17)
        gw17_performance = player['performance']['17']
        assert gw17_performance == 21, f"Expected 21 points in GW17, got {gw17_performance}"
    
    def test_gw18_player_120_mid_20_points(self, player_info):
        """Test GW19: player ID 120 is MID with 16 points"""
        # Find player with ID 120
        player = player_info.get(str(120), None)
        
        assert player is not None, "Player with ID 120 not found"
        assert player['position'] == 'MID', f"Expected position MID, got {player['position']}"
        
        # Find GW19 performance (index 18 for GW19)
        gw18_performance = player['performance']['18']

        assert gw18_performance == 20, f"Expected 16 points in GW18, got {gw18_performance}"

    def test_player_performances_in_gws(self):
        """Test player_performances_in_gws function for player ID 107"""
        performances = fpldata.player_performances_in_gws(21, start_gw=0, end_gw=10)
        
        expected_performances = {
            '1': 6,
            '2': 6,
            '3': 4,
            '4': 1,
            '5': 3,
            '6': 9,
            '7': 11,
            '8': 3,
            '9': 7,
            '10': 13,
        }
        
        for gw, expected_points in expected_performances.items():
            assert str(gw) in performances, f"GW{gw} not found in performances"
            assert performances[str(gw)] == expected_points, f"Expected {expected_points} points in GW{gw}, got {performances[str(gw)]}"
