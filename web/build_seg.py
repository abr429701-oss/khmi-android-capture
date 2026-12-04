import json,sys,os
d,out=sys.argv[1],sys.argv[2]
ts=json.load(open(d+'/ts.json'))['ts']
fr=sorted(f for f in os.listdir(d) if f.endswith('.jpg'))
with open(d+'/list.txt','w') as f:
    for i,n in enumerate(fr):
        dur=(ts[i+1]-ts[i])/1000 if i+1<len(fr) else 0.5
        f.write(f"file '{n}'\nduration {max(dur,0.001):.4f}\n")
    f.write(f"file '{fr[-1]}'\n")
rc=os.system(f"ffmpeg -y -v warning -f concat -safe 0 -i {d}/list.txt -vf scale=824:1830:flags=lanczos,fps=30,format=yuv420p -c:v libx264 -crf 16 -preset medium -r 30 {out}")
print("ffmpeg rc",rc)
print(len(fr),'frames ->',out)
