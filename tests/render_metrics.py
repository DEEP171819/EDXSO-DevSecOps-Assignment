from PIL import Image,ImageDraw,ImageFont

def render(d,path):
    img=Image.new("RGB",(1150,900),"#101b2a")
    draw=ImageDraw.Draw(img)
    font="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    bold="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    def t(x,y,text,size=16,color="#eff5fa",thick=False):
        draw.text((x,y),str(text),font=ImageFont.truetype(bold if thick else font,size),fill=color)
    t(35,26,"Studio operations",32,thick=True)
    t(35,73,"Rendered from live /api/ops JSON (not a browser screenshot)",17,"#a9bbcd")
    tiles=[("Requests / sec",d["request_rate"]),("Server error rate",str(d["error_rate"])+"%"),("p95 response",str(d["p95_ms"])+" ms"),
           ("Queued jobs",d["queue_length"]),("Running jobs",d["running"]),("Healthy workers",d["workers"]),
           ("Completed jobs",d["succeeded"]),("Job failure rate",str(d["job_failure_rate"])+"%"),("Access denials / throttles",f'{d["access_denials"]} / {d["rate_limits"]}')]
    for i,(label,value) in enumerate(tiles):
        x=35+(i%3)*365;y=115+(i//3)*100
        draw.rounded_rectangle((x,y,x+350,y+86),10,fill="#1a2a3b",outline="#36495c")
        t(x+15,y+10,label,15,"#a9bbcd");t(x+15,y+35,value,26,thick=True)
    t(35,425,"Actionable alerts",23,thick=True)
    t(35,461,d["probe"],16,"#a9bbcd")
    for i,alert in enumerate(d["alerts"]):
        y=505+i*59
        draw.line((35,y-6,1115,y-6),fill="#36495c")
        t(35,y,"FIRING" if alert["firing"] else "OK",16,"#ffb2aa" if alert["firing"] else "#8bdcaa",True)
        t(150,y,alert["name"],16,thick=True);t(490,y,alert["action"],15,"#a9bbcd")
    img.save(path)
