import pandas as pd

def test_night_window():
    hours=pd.Series([0,1,2,3,4,23])
    assert hours.between(0,3).tolist()==[True,True,True,True,False,False]
