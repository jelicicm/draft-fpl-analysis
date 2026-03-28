import pytest
from draft_fpl_analysis import data as fpldata


class TestPlayerData:
    """Test class for player_data functionality"""

    @pytest.fixture(scope="class")
    def player_info(self):
        """Fixture to get player data once for all tests"""
        return fpldata.player_data()

    def test_player_data_returns_dict(self, player_info):
        """Test that player_data returns a dictionary"""
        assert isinstance(player_info, dict)
        assert len(player_info) > 0


    def test_player_1_raya_gk_performance(self, player_info):
        """Test player ID 1: name contains Raya, position is GK, GW1-5 performance is [10, 6, 2, 6, 2]"""
        player = player_info.get('1', None)

        assert player is not None, "Player with ID 1 not found"
        assert 'Raya' in player['name'], f"Expected name to contain 'Raya', got {player['name']}"
        assert player['position'] == 'GK', f"Expected position GK, got {player['position']}"

        # Check performance for GW 1-5
        assert 'performance' in player, "Player missing 'performance' field"

        expected_performance = [10, 6, 2, 6, 2]
        actual_performance = [
            player['performance'].get('1', 0),
            player['performance'].get('2', 0),
            player['performance'].get('3', 0),
            player['performance'].get('4', 0),
            player['performance'].get('5', 0)
        ]

        assert actual_performance == expected_performance, \
            f"Expected GW1-5 performance {expected_performance}, got {actual_performance}"


    def test_player_342_bogle_def(self, player_info):
        """Test player ID 342: name contains Bogle, position is DEF"""
        player = player_info.get('342', None)

        assert player is not None, "Player with ID 342 not found"
        assert 'Bogle' in player['name'], f"Expected name to contain 'Bogle', got {player['name']}"
        assert player['position'] == 'DEF', f"Expected position DEF, got {player['position']}"

    def test_player_404_akanji_def(self, player_info):
        """Test player ID 404: name contains Akanji, position is DEF"""
        player = player_info.get('404', None)

        assert player is not None, "Player with ID 404 not found"
        assert 'Akanji' in player['name'], f"Expected name to contain 'Akanji', got {player['name']}"
        assert player['position'] == 'DEF', f"Expected position DEF, got {player['position']}"

    def test_player_424_bobb_mid_performance(self, player_info):
        """Test player ID 424: name contains Bobb, position is MID, GW1-5 performance is [6,2,2,1,0]"""
        player = player_info.get('424', None)

        assert player is not None, "Player with ID 424 not found"
        assert 'Bobb' in player['name'], f"Expected name to contain 'Bobb', got {player['name']}"
        assert player['position'] == 'MID', f"Expected position MID, got {player['position']}"

        # Check performance for GW 1-5
        assert 'performance' in player, "Player missing 'performance' field"

        expected_performance = [6, 2, 2, 1, 0]
        actual_performance = [
            player['performance'].get('1', 0),
            player['performance'].get('2', 0),
            player['performance'].get('3', 0),
            player['performance'].get('4', 0),
            player['performance'].get('5', 0)
        ]

        assert actual_performance == expected_performance, \
            f"Expected GW1-5 performance {expected_performance}, got {actual_performance}"


    def test_player_661_gyokeres_fwd_performance(self, player_info):
        """Test player ID 661: name contains Viktor, position is FWD, GW1-5 performance is [1,12,1,6,2]"""
        player = player_info.get('661', None)

        assert player is not None, "Player with ID 661 not found"
        assert 'Viktor' in player['name'], f"Expected name to contain 'Viktor', got {player['name']}"
        assert player['position'] == 'FWD', f"Expected position FWD, got {player['position']}"

        # Check performance for GW 1-5
        assert 'performance' in player, "Player missing 'performance' field"

        expected_performance = [1, 12, 1, 6, 2]
        actual_performance = [
            player['performance'].get('1', 0),
            player['performance'].get('2', 0),
            player['performance'].get('3', 0),
            player['performance'].get('4', 0),
            player['performance'].get('5', 0)
        ]

        assert actual_performance == expected_performance, \
            f"Expected GW1-5 performance {expected_performance}, got {actual_performance}"

    def test_player_structure(self, player_info):
        """Test that players have the expected structure"""
        for player_id, player in player_info.items():
            assert 'id' in player or player_id, "Player missing identifier"
            assert 'name' in player, f"Player {player_id} missing 'name' field"
            assert 'performance' in player, f"Player {player_id} missing 'performance' field"
            assert 'position' in player, f"Player {player_id} missing 'position' field"
            assert isinstance(player['performance'], dict), \
                f"Player {player_id} performance should be a dict"
    
    def test_valid_positions(self, player_info):
        """Test that all players have valid positions"""
        valid_positions = {'GK', 'DEF', 'MID', 'FWD'}
        for player_id, player in player_info.items():
            assert player['position'] in valid_positions, \
                f"Player {player_id} has invalid position: {player['position']}"

