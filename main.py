import sys
import subprocess
import shutil
import yt_dlp
import os
import re
import threading
import json
from tkinter import *
from tkinter import filedialog
from appdirs import user_config_dir
from tkinter import simpledialog

configPath = os.path.join(user_config_dir("ytdlpUi"), "config.json")
master = Tk()
master.title('Youtube Downloader')
master.geometry("400x280")
master.resizable(False, False)

si = subprocess.STARTUPINFO()
si.dwFlags |= subprocess.STARTF_USESHOWWINDOW

createNoWindow = 0x08000000

giveBackAudio = None
giveBackVideo = None

def loadConfig():
    config = {}
    if not os.path.exists(configPath):
        defaultButton = Button(master, text="Select Default Video Folder", command=lambda: selectVideoDefault(defaultButton))
        defaultButton.place(x=200, y=140, anchor='center')
    else:
        with open(configPath, "r") as f:
            config = json.load(f)
        mainUi(config)
    return config

def saveConfig(config):
    os.makedirs(os.path.dirname(configPath), exist_ok=True)
    with open(configPath, "w") as f:
        json.dump(config, f, indent=4)

def selectAudioDefault(defaultButton):
    global giveBackAudio
    global giveBackVideo
    giveBackAudio = filedialog.askdirectory().replace("/", "\\")
    config["defaultVideoFolder"] = giveBackVideo
    config["defaultAudioFolder"] = giveBackAudio
    saveConfig(config)
    mainUi(config)
    defaultButton.destroy()

def selectVideoDefault(defaultButton):
    global giveBackVideo
    giveBackVideo = filedialog.askdirectory().replace("/", "\\")
    defaultButton.config(text="Select Default Audio Folder", command=lambda: selectAudioDefault(defaultButton))

def resourcePath(relativePath):
    try:
        basePath = sys._MEIPASS
    except Exception:
        basePath = os.path.abspath(".")
    return os.path.join(basePath, relativePath)

master.iconbitmap(resourcePath('youtube.ico'))
FFMPEG_PATH = resourcePath(os.path.join("ffmpeg", "ffmpeg.exe"))
FFPROBE_PATH = resourcePath(os.path.join("ffmpeg", "ffprobe.exe"))

def doDownloadVideo(videoUrl, ytdOutput, fileName):
    if "youtube.com" in videoUrl or "youtu.be" in videoUrl:
        tempName = 'Ytempdownload.mp4'
    else:
        if os.path.exists(os.path.join(ytdOutput, fileName + '.mp4')):
            progressText.config(text="Theres already a file with that name")
            return
        else:
            tempName = fileName + '.mp4'
    
    ydl_opts = {
        'format': 'bestvideo+bestaudio/best',  
        'merge_output_format': 'mp4',                                           
        'outtmpl': os.path.join(ytdOutput, tempName),                 
        'quiet': False,                                    
        'noplaylist': True                            
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([videoUrl])

def doDownloadAudio(video_url, ytdOutput, outputName):
    if os.path.exists(os.path.join(ytdOutput, outputName + '.mp3')):
        progressText.config(text="Theres already a file with that name")
        return
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': os.path.join(ytdOutput, outputName + '.%(ext)s'),
        'quiet': False,
        'noplaylist': True,
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([video_url])

def getTotalFrames(ytdOutput):
    cmd = [
        FFPROBE_PATH,
        "-v", "error",
        "-select_streams", "v:0",
        "-count_frames",
        "-show_entries", "stream=nb_read_frames",
        "-of", "default=nokey=1:noprint_wrappers=1",
        os.path.join(ytdOutput, "Ytempdownload.mp4")
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, creationflags=createNoWindow, startupinfo=si)
    return int(result.stdout.strip())

def doFfmpeg(outputFileName, directory, progress):
    output_file = os.path.join(directory, outputFileName)
    
    command = [
        FFMPEG_PATH,
        "-i", os.path.join(directory, "Ytempdownload.mp4"),
        "-c:v", "libx264",
        "-preset", "slow",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        output_file
    ]

    result = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, creationflags=createNoWindow, startupinfo=si)
    realTimeFrames = re.compile(r"frame=\s*(\d+)")
    
    for line in result.stdout:
        line = line.strip()
        match = realTimeFrames.search(line)
        if match:
            progress["currentFrame"] = int(match.group(1))
    result.wait()
    return output_file

def fullDownload(videoUrl, fileName, location, progress):
    if os.path.exists(location):
        progress["yt-dlp"] = True
        if currentMode == 'video':
            try:
                doDownloadVideo(videoUrl, location, fileName)
            except:
                progressText.config(text="Invalid url")
                return
            if "youtube.com" in videoUrl or "youtu.be" in videoUrl:
                global totalFrames
                totalFrames = getTotalFrames(location)

                progress["running"] = True
                progress["yt-dlp"] = False
                
                try:
                    doFfmpeg(fileName + '.mp4', location, progress)
                except:
                    progressText.config(text="Theres already a file with that name")
                    os.remove(os.path.join(location, "Ytempdownload.mp4"))
                    return
                
                os.remove(os.path.join(location, "Ytempdownload.mp4"))

                progress["running"] = False
            else:
                progress["yt-dlp"] = False
        else:
            try:
                doDownloadAudio(videoUrl, location, fileName)
            except:
                progressText.config(text="Invalid url")
            progress["yt-dlp"] = False
        progress["finished"] = True
    else:
        if exploreUsed:
            progress["folderNotExist"] = True
            progressText.config(text="Folder No Longer Exists")
        else:
            progress["folderNotExist"] = True
            progressText.config(text="Default Folder No Longer Exists\nPlease Change Default Folder")
            

def videoAudioSwitch():
    global currentMode
    global location
    if currentMode == 'video':
        modeIndicator.config(text='Mode: audio')
        button4.pack_forget()
        button5.pack(expand=True, fill="both")
        currentMode = 'audio'
        if not exploreUsed:
            location = config["defaultAudioFolder"]
            yourFolder.config(text=f'Default: {location}')
    else:
        modeIndicator.config(text='Mode: video')
        button5.pack_forget()
        button4.pack(expand=True, fill="both")
        currentMode = 'video'
        if not exploreUsed:
            location = config["defaultVideoFolder"]
            yourFolder.config(text=f'Default: {location}')

def updateProgressText():
    if not progress["folderNotExist"]:
        if progress.get("running"):
            if totalFrames:
                progressText.config(text=f"{progress['currentFrame']}/{totalFrames}")
            else:
                if progress['currentFrame'] == 0:
                    progressText.config(text="")
                else:
                    progressText.config(text=f"{progress['currentFrame']} frames")
            button2.config(state="disabled")
        elif progress.get("yt-dlp"):
            progressText.config(text="Downloading...")
        else:
            if progress.get("finished"):
                progressText.config(text="finished!")
            else:
                progressText.config(text="")
            button2.config(state="normal")
    master.after(100, updateProgressText)
def doEverything():
    videoUrl = e1.get()
    fileName = e2.get()
    
    threading.Thread(target=fullDownload, args=(videoUrl, fileName, location, progress),
    daemon=True).start()

def clearAll():
    e1.delete(0, END)
    e2.delete(0, END)

def fileExploration():
    global location, exploreUsed
    location = filedialog.askdirectory().replace("/", "\\")
    yourFolder.config(text=f'folder: {location}')
    exploreUsed = True

folderIcon = PhotoImage(file=resourcePath("rsz_12482702.png"))
resetIcon = PhotoImage(file=resourcePath("reseticon.png"))
videoIcon = PhotoImage(file=resourcePath("video_icon.png"))
audioIcon = PhotoImage(file=resourcePath("audio_icon.png"))

progress = {"currentFrame": 0, "running": False, "finished": False, "yt-dlp": False, "folderNotExist": False}

location = None
totalFrames = None
currentMode = 'video'
exploreUsed = False

def showDefaultSelection():
    global giveBackVideo, giveBackAudio, exploreUsed
    
    for widget in master.winfo_children():
        widget.place_forget()
        widget.pack_forget()
        widget.grid_forget()
    
    exploreUsed = False
 
    defaultButton = Button(master, text="Select Default Video Folder", command=lambda: selectVideoDefault(defaultButton))
    defaultButton.place(x=200, y=140, anchor='center')

l1 = Label(master, text='Download video/audio', font=("Arial", 20, "bold"), fg="darkred")
l2 = Label(master, text='tiktok/youtube', font=("Arial", 11, "bold"), fg="darkred")

progressText = Label(master, text="")
modeIndicator = Label(master, text='Mode: video', font=("Arial", 7, "bold"))

e1 = Entry(master)
e2 = Entry(master)

cell = Frame(master, width=40, height=40, bg=master.cget("bg"))
cell.grid_propagate(False)

cell2 = Frame(master, width=40, height=40, bg=master.cget("bg"))
cell2.grid_propagate(False)

cell3 = Frame(master, width=40, height=40, bg=master.cget("bg"))
cell3.grid_propagate(False)

yourFolder = Label(master, text=f'Default: {location}', font=("Arial", 9, "bold"))

button1 = Button(cell, image=folderIcon, command=fileExploration)
button2 = Button(master, text='Download', width=10, height=1, font=("Arial", 9, "bold"), command=doEverything)
button3 = Button(cell2, image=resetIcon, command=clearAll)
button4 = Button(cell3, image=audioIcon, command=videoAudioSwitch)
button5 = Button(cell3, image=videoIcon, command=videoAudioSwitch)
button6 = Button(master, text='Change Default', command=showDefaultSelection)

def mainUi(config):
    global location
    location = config["defaultVideoFolder"]
    l1.place(x=200, y=20, anchor="center")
    l2.place(x=200, y=45, anchor="center")
    
    progressText.place(x=200, y=250, anchor="center")
    modeIndicator.place(x=335, y=235, anchor="center")

    Label(master, text='Enter video Url', font=("Arial", 9, "bold")).grid(row=1, pady=(60,10), padx=(70,0))
    Label(master, text='Enter file name', font=("Arial", 9, "bold")).grid(row=2, pady=(0,20), padx=(70,0))
    Label(master, text='Choose folder', font=("Arial", 9, "bold")).grid(row=3, pady=(0,20), padx=(110,0))
    Label(master, text='Clear Text', font=("Arial", 7, "bold")).place(x=335, y=260, anchor="center")

    e1.grid(row=1, column=1, pady=(60,10), padx=(0,0))
    e2.grid(row=2, column=1, pady=(0,10), padx=(0,0))

    cell2.place(x=380, y=260, anchor="center")
    cell.place(x=230, y=144, anchor="center")
    cell3.place(x=380, y=235, anchor="center")
    
    yourFolder.config(text=f'Default: {location}')
    yourFolder.place(x=200, y=180, anchor="center")
    
    button1.pack(expand=True, fill="both")  
    button2.place(x=160,y=210)
    button3.pack(expand=True, fill="both")
    button4.pack(expand=True, fill="both")
    button6.place(x=55, y=260, anchor='center')

    updateProgressText()
config = loadConfig()
mainloop()