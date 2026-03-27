import pytest
import numpy as np
from draft_fpl_analysis import fpldata


class TestHumanTeams:
    """Test class for human_teams functionality"""
    
    @pytest.fixture(scope="class")
    def human_teams_data(self):
        """Fixture to get human teams data once for all tests"""
        return fpldata.human_teams()[0]
    
    # @pytest.fixture(scope="class")
    # def player_info(self):
    #     """Fixture to get player data once for all tests"""
    #     return fpldata.player_data()
    
    def test_human_teams_returns_dict(self, human_teams_data):
        """Test that human_teams returns a dictionary"""

        assert isinstance(human_teams_data, np.ndarray)
        assert human_teams_data.shape == (8, 38, 15)
    
    def test_team_64617_gw1_points(self):
        """Test that team 64617 had 36 points in gameweek 1"""
        # Get team data (handle both string and int keys)
        team_64617_gw1_points = fpldata.team_points_in_gw(64617, 1)
        
        assert team_64617_gw1_points == 36
        
    def test_team_60852_gw2_points(self):
        """Test that team 60852 had 72 points in gameweek 2"""
        # Get team data (handle both string and int keys)
        team_60852_gw2_points = fpldata.team_points_in_gw(60852, 2)
        
        assert team_60852_gw2_points == 72, f'team found is {fpldata.printable_team(fpldata.team_in_gw(60852, 2))}'
