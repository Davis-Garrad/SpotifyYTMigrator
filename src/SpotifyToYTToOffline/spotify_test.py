import spotify_interface

interf = spotify_interface.Spotify()
interf.request_access_token()
interf.save_information()
