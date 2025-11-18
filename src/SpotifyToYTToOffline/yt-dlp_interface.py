import os
import shutil
import sys
import subprocess
import eyed3
import re
import time

# yt set search_music true,exit
#yt ddir (download directory),/(search terms), da 1,exit

RECORD_FILE = './tracks/listing.txt'

def download_track(title, artist, album, final_path):
    listing = f'{title}:{artist}:{album}'
    print(f'Working on listing {listing}')
    outgoing =  f'{final_path}/{re.sub(r'\W+', '', title)}{re.sub(r'\W+', '', artist)}{re.sub(r'\W+', '', album)}.mp3'
    
    with open(RECORD_FILE, 'a') as file:
        file.close() # make sure it exists
    with open(RECORD_FILE, 'r') as file:
        index = file.read().find(listing)

    if(index == -1):
        incoming = ''
        download_index = 1
        while(incoming == ''):
            try:
                subprocess.run(['yt', f'set -t search_music true,set -t ddir ./tracks/tmp,/{title} {artist} {album} -c music,da 1,exit'],stdout=open(os.devnull, 'wb'))
                tmpfiles = os.listdir('./tracks/tmp')
                incoming = tmpfiles[0]
            except KeyboardInterrupt:
                raise KeyboardInterrupt()
            except:
                print(f'Failed. Trying the next ({download_index})')
                download_index += 1
                if(download_index > 25):
                    print('Failed too many times. Moving on')
                    return

        print(f'Found {incoming}')
    
        song = eyed3.load(f'./tracks/tmp/{incoming}')
        tag = song.tag
        tag.artist = artist
        tag.title = title
        tag.album = album
        tag.album_artist = artist
        song.tag.save()

    os.makedirs(final_path, exist_ok=True)
    
    if(index == -1):
        print(f'New origin {title}, {artist}, {album}')
        shutil.move(f'./tracks/tmp/{incoming}', outgoing)
        with open(RECORD_FILE, 'a') as file:
            file.write(f'{listing}\t{outgoing}\n')
    else:
        origin = ''
        with open(RECORD_FILE, 'r') as file:
            data = file.read()[index:]
            origin = data.split('\t')[1].split('\n')[0]
            name = os.path.basename(origin)
        try:
            print(f'Linking {title}, {artist}, {album}')
            os.link(origin, outgoing)
        except:
            print(f'Could not link existing file {title} ({artist}) to {final_path}')
        
def download_playlist(playlist_infodir, playlist_finaldir):
    with open(f'{playlist_infodir}/tracklist.txt', 'r') as file:
        trackinfos = file.readlines()
    
    tracks = []
    for i in trackinfos:
        splitinfo = i[:-1].split('\t\t\t') # remove newline at the end!
        tracks += [{ 'title': splitinfo[0], 'artist': splitinfo[1], 'album': splitinfo[2] }]

    for t in tracks:
        download_track(t['title'], t['artist'], t['album'], playlist_finaldir)

def download_playlists():
    playlists = os.listdir('./playlists')
    infodirectories = [ f'./playlists/{i}' for i in playlists ]
    finaldirectories = [ f'./tracks/playlists/{i}' for i in playlists ]
    
    i = 1
    for info, final, name in zip(infodirectories, finaldirectories, playlists):
        print(f'Starting on playlist {name} ({i}/{len(playlists)})')
        download_playlist(info, final)
        i += 1

download_playlists()

