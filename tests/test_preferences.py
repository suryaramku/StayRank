import sqlite3
import unittest
from src.local import search
from src.constraints import parse_constraints
from src.preferences import requested, amenity_index, eligible_ids


class PreferenceTests(unittest.TestCase):
    def test_intent(self):
        self.assertEqual(requested("quiet with Wi-Fi and free parking"), ["Free parking","Wifi"])
        self.assertEqual(requested("pet-friendly with an EV charger"), ["EV charger","Pets allowed"])
        self.assertEqual(requested("no parking needed"), [])
        self.assertEqual(parse_constraints("private patio up to $1,200"), {"max_price":1200})
        self.assertEqual(parse_constraints("private room in an apartment $90 max"),
                         {"max_price":90,"room_type":"Private room"})

    def test_intersection_before_limit(self):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE VIRTUAL TABLE stays USING fts5(city,price,room,name,area,amenities,description)")
        for raw in ['["Paid parking on premises"]','["Free street parking","Wifi"]','["Wifi"]']:
            db.execute("INSERT INTO stays VALUES('austin',90,'Private room','quiet','',?,'')",(raw,))
        allowed = eligible_ids(amenity_index(db),requested("WiFi with free parking"))
        self.assertEqual(allowed,{2})
        self.assertEqual(search(db,"quiet","austin",1,allowed)[0][0],2)
        self.assertEqual(search(db,"quiet","austin",1,set()),[])
        db.close()
