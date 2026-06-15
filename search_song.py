from ytmusicapi import YTMusic
ytmusic = YTMusic()
results = ytmusic.search('FAVHELLA ANGELPLAYA T-Mass Mc Guidanny', filter='songs')
if results:
    video_id = results[0]['videoId']
    link = f'https://music.youtube.com/watch?v={video_id}'
    print(link)
else:
    print('No results found')
