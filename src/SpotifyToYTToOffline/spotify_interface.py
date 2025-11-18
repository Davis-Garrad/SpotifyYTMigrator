import requests
import socket
import base64
import uuid
import time
import ssl
import os

client_id = 'f647751c7fc545ce839839d3565250a9'
client_secret = '84cf8b3a15464f469280a10ee4da0d91'
HOST = '127.0.0.1'
PORT = 8888

base_url = 'https://api.spotify.com/v1/'

class Spotify:
    def __init__(self):
        self.state = str(uuid.uuid4()).replace('-','')[:16]
        self.scope = 'user-read-private user-read-email playlist-read-private user-library-read'
        self.client_id = client_id
        self.redirect = 'http://127.0.0.1:8888'

        request_params = { 
               'response_type': 'code',
               'client_id': self.client_id,
               'scope': self.scope,
               'redirect_uri': self.redirect,
               'state': self.state,
               }
        
        request_uri = 'https://accounts.spotify.com/authorize?'

        self.login_request = requests.get(request_uri, params=request_params)
        print('Please follow the below link to log in\n', self.login_request.url)

        context = ssl.create_default_context(purpose=ssl.Purpose.CLIENT_AUTH)
        context.load_default_certs(purpose=ssl.Purpose.CLIENT_AUTH)
        
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM, proto=0) as stream:
            stream.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            stream.bind((HOST, PORT))

            stream.listen()
            conn, addr = stream.accept()
            with conn:
                print('connected by ', addr)
                chunks = []
                while True:
                    data = conn.recv(1024)
                    self.login_response = data
                    if(data is not None):
                        break
                    chunks.append(data)
            stream.close()
            data = b''.join(chunks)
            
            subject = self.login_response.decode('utf-8')
            splits = subject.split('\r\n')
            #print(splits)
            self.login_response = {
                    'header': splits[0],
                    'host': splits[1],
                    'useragent': splits[2],
                    'accept': splits[3],
                    'accept-lang': splits[4],
                    'accept-enc': splits[5],
                    'connection': splits[6],
                    'upgrade_insecure': splits[7],
                    'sec_fetch_dest': splits[8],
                    # whatever
                    }

    def request_access_token(self):
        content_type = 'application/x-www-form-urlencoded'
        
        self.login_code = self.login_response['header'].split('=')[1].split('&')[0]

        body = {
                'grant_type': 'authorization_code',
                'code': self.login_code,
                'redirect_uri': self.redirect,
                }
        headers = {
                'content-type': 'application/x-www-form-urlencoded',
                'Authorization': 'Basic ' + str(base64.b64encode(bytes(f'{client_id}:{client_secret}', 'ascii')).decode('ascii')),
                }
        #print(headers)
        url = 'https://accounts.spotify.com/api/token'
        
        self.token_request = requests.post(url, headers=headers, data=body).json()
        self.auth_token = self.token_request['access_token']
        self.standard_header = {'Authorization': f'Bearer {self.auth_token}'}

    def get_playlists(self):
        req_url = base_url + 'me/playlists'
        params = {'limit': 50, 'offset': 0}

        playlists = []

        while(req_url is not None):
            resp = requests.get(req_url, params=params, headers=self.standard_header).json()
            req_url = resp['next']
            playlists += resp['items']
        names = [ i['name'] for i in playlists ]
        self.playlists = playlists
        self.playlist_names = names

    def get_songs_on_playlist(self, plindex):
        if('tracks' in self.playlists[plindex].keys()):
            req_url = self.playlists[plindex]['tracks']['href']
        else:
            return
        
        if('track_info' not in self.playlists[plindex].keys()):
            self.playlists[plindex]['track_info'] = []
        offset = len(self.playlists[plindex]['track_info'])
        track_info = []
        playlist_name = self.playlist_names[plindex]

        names = []
        artists = []
        albums = []

        while(req_url is not None):
            print(f'Getting songs for playlist {playlist_name} (offset {offset})')
            resp = requests.get(req_url, headers=self.standard_header, params={'offset': offset})
            if not(resp.ok):
                print(resp.status())
            resp = resp.json()
            req_url = resp['next']
            offset = resp['offset']
            
            names += [ i['track']['name'] for i in resp['items'] ]
            artists += [ [ j['name'] for j in i['track']['artists'] ] for i in resp['items'] ]
            albums += [ i['track']['album']['name'] for i in resp['items'] ]
        
        for name, arters, alb in zip(names, artists, albums):
            track_info += [{'title': name, 'artists': arters, 'album': alb}]
        self.playlists[plindex]['track_info'] += track_info

    def get_saved_tracks(self):
        req_url = base_url + 'me/tracks'

        params = {'limit': 50, 'offset': 0}
        total = '?'
        offset = 0

        self.playlists += [{ 'name': 'Liked Songs', 'description': 'the mix', 'track_info': [] }]
        self.playlist_names += ['Liked Songs']

        tracks = []

        while(req_url is not None):
            print(f'Working on liked songs (offset={offset}/{total})')
            resp = requests.get(req_url, params=params, headers=self.standard_header).json()
            offset = resp['offset']
            req_url = resp['next']
            total = resp['total']

            items = resp['items']
            for i in items:
                t = i['track']
                track = {'title': t['name'], 'artists': [ j['name'] for j in t['artists'] ], 'album': t['album']['name'] }
                tracks += [track]

        self.playlists[-1]['track_info'] = tracks

    def scrape_all_playlists(self):
        self.get_playlists()
        for i in range(len(self.playlists)):
            self.get_songs_on_playlist(i)
        self.get_saved_tracks()

    def save_information(self):
        self.scrape_all_playlists()
        for i in range(len(self.playlists)):
            print(f'Saving playlist {i}/{len(self.playlists)} ({self.playlist_names[i]})')
            pl = self.playlists[i]
            playlist_title = pl['name']
            playlist_desc = pl['description']

            filepath = f'playlists/{playlist_title}/info.txt'
            filepath_tracklist = f'playlists/{playlist_title}/tracklist.txt'

            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, 'w') as f:
                f.write(f'DESC: {playlist_desc}')
            with open(filepath_tracklist, 'w') as f:
                lines = [ i['title'] + '\t\t\t' + ','.join(i['artists']) + '\t\t\t' + i['album'] for i in pl['track_info'] ]
                f.write('\n'.join(lines) + '\n')
