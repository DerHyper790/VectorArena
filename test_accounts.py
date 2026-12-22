import os
import time
import unittest

os.environ["VECTOR_DB"] = ":memory:"
import server
import accounts
import royale


class AccountTests(unittest.TestCase):
    def setUp(self):
        accounts.FIREBASE_KEY = ""
        accounts.CLOUD = False

    def test_account_relogin_and_role(self):
        email = "test_" + str(time.time_ns()) + "@example.com"
        token = accounts.authenticate(server.DB, email, "long-password", True)
        first = server.join({"token":token})
        user = server.USERS[server.digest(token)]
        user["profile"]["credits"] = 2345
        server.save(user)
        server.DB.execute("UPDATE accounts SET role='developer' WHERE email=?", (email,))
        server.DB.commit()
        new_token = accounts.authenticate(server.DB, email, "long-password")
        self.assertIsNone(accounts.resolve(server.DB, token))
        server.disconnect(user)
        server.join({"token":new_token})
        restored = server.USERS[server.digest(new_token)]
        self.assertEqual(restored["profile"]["credits"], 2345)
        self.assertEqual(restored["role"], "developer")
        server.disconnect(restored)

    def test_password_and_role_protection(self):
        email = "test_" + str(time.time_ns()) + "@example.com"
        token = accounts.authenticate(server.DB, email, "long-password", True)
        with self.assertRaises(ValueError):
            accounts.authenticate(server.DB, email, "wrong-password")
        server.join({"token":token})
        user = server.USERS[server.digest(token)]
        with self.assertRaises(ValueError):
            server.command(user, {"action":"dev_start"})
        server.disconnect(user)

    def test_dev_room_is_stationary_and_grants(self):
        guest = server.join({})
        user = server.USERS[server.digest(guest["token"])]
        user["role"] = "developer"
        server.command(user, {"action":"dev_start"})
        room = server.ROOMS[user["room"]]
        self.assertTrue(room["dev"])
        server.command(user, {"action":"dev_grant","value":"pump"})
        self.assertTrue(any(v and v.startswith("pump@") for v in room["actors"][user["id"]]["inv"]))
        target = room["actors"]["target_0"]
        pos = (target["x"], target["y"])
        royale.simulate(room, time.monotonic(), .03, vars(server))
        self.assertEqual(pos, (target["x"], target["y"]))
        server.disconnect(user)
        server.ROOMS.pop(room["id"], None)


if __name__ == "__main__":
    unittest.main()
