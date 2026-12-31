"""Table frame in metres (z=0 at the surface), angles in radians."""

from math import acos, asin, atan2, cos, hypot, pi, sin, sqrt


FOCAL,COSINE=6400/22.212,sqrt(.75)

def xy(u, v, z=0):
    """Intersect head-camera rays (column, row) with a horizontal plane."""
    h=(240.-v)/FOCAL
    d=(.543-z)/(COSINE-.5*h)
    return (u-320.)*d/FOCAL,(.5+COSINE*h)*d-.41


UPPER,FOREARM=.264,hypot(.245,.056)

def wrist(base,r,z,angle,roll,g,swivel=None):
    if not abs(roll)<=3.14:return
    a,b=UPPER,FOREARM
    c=(a*a+b*b-r*r-z*z)/(2*a*b)
    flat=swivel is None
    if not abs(c)<=(1+1e-12 if flat else 1):return
    bend=acos(max(-1,min(1,c)))
    shoulder=pi-atan2(z,r)-atan2(b*sin(bend),a-b*(cos(bend) if flat else c))
    elbow=bend-atan2(.056,.245)
    pitch=shoulder-elbow
    return [base,shoulder,elbow,pitch-pi/2+angle if flat else pitch-angle,0 if flat else swivel,roll,g]

def ik(side, x, y, z, yaw=0, grip=1, tilt=None):
    """Left (-1) or right (+1) command for the 145 mm tool point, else None.

    yaw is the XY bearing toward finger 8. grip goes from closed to open.
    Tilt outward from vertical down, by default only as needed for reach.
    """
    if side not in (-1, 1) or not 0 <= grip <= 1:
        return None
    x, y, z = x - .3*side, y + .45, z - .1005
    # Joint 5 stays straight. Only its lateral offset breaks planarity.
    r2 = x*x + y*y - .0005**2
    if r2 <= 0:
        return None
    r = sqrt(r2)
    base = atan2(-x, y) + atan2(.0005, r)
    r -= .02
    reach,tool=UPPER+FOREARM,.2417
    if tilt is None:
        tilt = 0
        if hypot(r, z + tool) > reach:
            d = hypot(r, z)
            if d > reach + tool:
                return None
            tilt = atan2(z, r) + asin(min(1, (d*d + tool**2 - reach**2)/(2*d*tool)))
    if not -pi/2 < tilt < pi/2:
        return None
    r, z = r - tool*sin(tilt), z + tool*cos(tilt)
    return wrist(base,r,z,tilt,atan2(sin(base-yaw),cos(base-yaw)*cos(tilt)),grip)

import numpy as np
import cv2
from math import ceil

REST = np.array([[0.]*6+[1.]]*2)
CLEAR = REST.copy()
CLEAR[:,0] = .8,-.8
CLEAR[:,2] = .11

def uv(x,y,z=0):
    h,t=.543-z,y+.41
    f=FOCAL/(.5*t+COSINE*h)
    return 320+x*f,240+(.5*h-COSINE*t)*f

def unit(v):
    return v/np.linalg.norm(v)

def heading(a):
    return np.array([cos(a),sin(a)])

def perp(d):
    return np.array([-d[1],d[0]])

def axes(a):
    d=heading(a)
    return d,perp(d)

def basis(a):
    return [np.array([*v,0]) for v in axes(a)]

def grid_xy(p,d,x,y):
    return p+x[:,None,None]*d+y[:,None]*perp(d)


def metric(u,v,z=0):
    return np.array(xy(u,v,z)).T

def metric32(u,v,z=0):
    return np.float32(xy(u,v,z)).T

def jaw(width):
    return min(1,max(.14,(width+.011)/.108))

def azimuth(t):
    return atan2(t[1],t[0])

def gap_xy(a,b):
    return hypot(a[0]-b[0],a[1]-b[1])

def cost(side,p):
    return hypot(p[0]-.3*side,p[1]+.45)

def ranked(options):
    return min(options,key=lambda x:x[0],default=None)

def hands(a,b):
    return sorted((max(cost(s,a),cost(s,b)),s) for s in (-1,1))

def one_arm(a,b):
    return hands(a,b)[0][0]

def arm_span(a,b,c):
    return .02-.264*cos(a)+.245*cos(b-a)-.056*sin(b-a)+.2417*cos(a-b-c)

def tool_pitch(q):
    return q[3]-q[1]+q[2]+pi/2

def ease(t,scale=1):
    return scale*t*t*(3-2*t)

def ramp(n,scale=1):
    return ease(np.linspace(0,1,n)[1:],scale)

def cycle(a,b,n,k):
    return enumerate(np.r_[np.linspace(a,b,n),np.linspace(b,a,k)])

def travel_time(a,b,n,rate=90):
    return max(n,ceil(rate*gap_xy(a,b)))

def pick_path(s,a,b,w,over,margin=.24,load=0,turn=0):
    # Plan the complete traverse before closing either hand.
    g=jaw(w)
    opened=min(1,g+(.52 if w<.005 else margin))
    poses=[]
    for p in (a,b):
        x,y,z,angle=p[:4]
        if load:angle+=turn
        contact=z
        for _ in range(3):
            low=ik(s,x,y,contact,angle,opened)
            if not low:return
            pitch=tool_pitch(low)
            # 12.57 mm from the nominal tool point to the end of the pads.
            reach=.01257*cos(pitch)+(.054*opened-.007)*abs(sin(pitch)*sin(low[5]))
            if contact>=reach+.001:
                break
            contact=reach+.0015
            if contact>z+.006:
                return
        else:
            return
        high=ik(s,x,y,over,angle,opened)
        if not high:return
        poses.extend([high,low])
    up,src,out,dst=poses
    if not load:
        turns=[j*pi for j in (-1,0,1) if all(abs(q[5]+j*pi)<=3.14 for q in poses)]
        turn=min(turns,key=lambda d:abs(up[5]+d)+abs(out[5]+d))
        for q in poses:
            q[5]+=turn
    if abs(up[5]-out[5])>pi+.01:
        return
    # Keep the approach opening when a narrower contact is visible.
    if load:g=min(g,jaw(a[4]))
    tall=max(load,w)>.055
    carry=travel_time(a,b,14,84) if tall or load else 14
    # A placement is a pickup in reverse, with its own timing.
    return (grasp_cycle(up,src,g,12,7,9 if tall else 6,14 if tall else 9)
            +grasp_cycle(out,dst,g,8,6,12 if tall else 8,carry)[::-1])

class Motion:
    def __init__(self,text):
        self.text=text
        self.q=self.anchor=REST
        self.rate=30
        self.moves=[]
        self.spent=0

    def __call__(self,q,n,side=0):
        if self.q is None or q is None or not side and (q[0] is None or q[1] is None):
            self.q=None
            return
        # A single pose moves one wrist. A pair advances both on the same clock.
        goal=self.q.copy()
        if side: goal[(side+1)//2]=q
        else: goal[:]=q
        delta=goal-self.q
        n=max(n,ceil(abs(delta[:,:6]).max()*10))
        u=np.arange(1,n+1).reshape(-1,1,1)/n
        self.moves.extend(self.q+ease(u)*delta)
        self.q=goal

    def follow(self,path,side=0):
        for q,n,*arm in path:self(q,n,arm[0] if arm else side)

    def take(self,path=(),side=0,end=None,limit=0,reserve=()):
        # Only deliver a feasible prefix with room for its planned release.
        self.follow(path,side)
        if end is not None:
            self(end,10)
            self(self.q,2)
        goal,n=self.q,len(self.moves)
        self.follow(reserve)
        actions,self.moves=self.moves,[]
        if self.q is None or limit and self.spent+len(actions)>limit:
            self.q=self.anchor
            return
        prior=self.anchor
        self.q=self.anchor=goal
        self.spent+=n
        # Smooth each complete path with the known starting point.
        a=np.array([prior]+actions[:n])
        if (a[:,:,6]<.4).any():
            a[1:-1,:,:6]+=np.diff(a[:,:,:6],2,axis=0)/4
        return a[1:].reshape(-1,14).tolist()

    def park(self,path=(),side=0):
        return self.take(path,side,CLEAR)

    def transfer(self,a,b,width,clearance=.075,pace=1,margin=.24,rate=28):
        self.rate=rate
        if 0<width<.084:
            for _,s in hands(a,b):
                plan=pick_path(s,a,b,width,max(a[2],b[2])+clearance,margin)
                if plan:
                    return self.park([(q,ceil(n*pace) if 2<=i<=5 else n) for i,(q,n) in enumerate(plan)],s)

# XY offset from the camera to the table origin.
RAY=np.array([0,.41])

def plane_xy(p,fraction):
    return p-(p+RAY)*fraction

def boxes(mask,*flags):
    for contour in outlines(mask,*flags):
        yield contour,*cv2.boundingRect(contour)

def components(mask):
    _,labels,stats,_=cv2.connectedComponentsWithStats(np.uint8(mask))
    for k,bounds in enumerate(stats[1:],1):
        yield labels,k,bounds

def strip_samples(im,origin,d,x,y,z=0,nearest=True):
    return visible(im,*uv(*grid_xy(origin,d,x,y).transpose(2,0,1),z),nearest)

def opening_map(points,pixels_per_metre,half):
    poly=np.int32((points*pixels_per_metre+half).round())
    shape=cv2.fillPoly(np.zeros((2*half,)*2,np.uint8),[poly],1)
    return poly,shape,cv2.distanceTransform(shape,cv2.DIST_L2,5)

def crust_mask(image,red,green,contrast,shade=-256):
    r,g,b=np.moveaxis(image.astype(int),-1,0)
    return (r>=red)&(g>green)&(r-b>contrast)&(g-b>shade)

def visible(image,u,v,nearest=True):
    if nearest:u,v=u.round(),v.round()
    return image[v.astype(int).clip(0,479),u.astype(int).clip(0,639)]

def hsv(im):
    return cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))

def morph(mask,n=1,opening=False):
    op=cv2.MORPH_OPEN if opening else cv2.MORPH_CLOSE
    return cv2.morphologyEx(np.uint8(mask),op,None,iterations=n)

def outlines(mask,holes=False,dense=False):
    mode=cv2.RETR_LIST if holes else cv2.RETR_EXTERNAL
    chain=cv2.CHAIN_APPROX_NONE if dense else cv2.CHAIN_APPROX_SIMPLE
    return cv2.findContours(np.uint8(mask),mode,chain)[0]

def long_side(p,turn=-90.):
    # Signed 1 selects the radians convention. Keep degrees for the other
    # callers to preserve both rounding and the sign of zero at a tie.
    c,(w,h),a=cv2.minAreaRect(p)
    if abs(turn)==1:a=a*pi/180+turn*pi*(turn*(h-w)>0)/2
    else:a=(a+turn*(w<h))*pi/180
    return c,max(w,h),min(w,h),a

def regions(mask,lo,hi):
    for labels,k,bounds in components(mask):
        if lo<bounds[4]<hi:
            region=labels==k
            yield region,*np.where(region)

# Fixed pinhole rays intersecting z=0. No image or episode state.
TABLE_X,TABLE_Y=xy(*np.ogrid[:480,:640][::-1])

def objects(im):
    h,s,a=hsv(im)
    # Low chroma connected to the frame belongs to the robot.
    gray=s.astype(np.uint16)*a<22*255
    _,l=cv2.connectedComponents(np.uint8(gray))
    arm=morph((l>0)&np.isin(l,np.r_[l[-1],l[:,0],l[:,-1]]),6)
    # Keep bright faces touching a finger. Reject wood and thin seams.
    f=((h<4)|(h>13)|gray)&(abs(TABLE_X)<.67)&(TABLE_Y<.47)&(TABLE_Y>-.41)&((arm==0)|(a>230))
    return morph(f,1,True)>0

def labels_for(im):
    return cv2.connectedComponents(np.uint8(objects(im)))[1]

def overhead(im,roof=False):
    # The two grids differ in scale, extent and pixel-centre convention.
    # The pinned calibration gives the same transform for either corner order.
    if roof:
        scale,origin,size,sigma=650,[360,264],(720,430),.66
    else:
        im=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY)
        scale,origin,size,sigma=500,[400,160],(800,500),.85
    p=np.float32([[0,0],[0,480],[640,0],[640,480]])
    to=metric32(*(p.T+.5*roof))*scale+np.float32(origin)
    A=cv2.getPerspectiveTransform(p,to)
    g=cv2.GaussianBlur(cv2.warpPerspective(im,A,size),(3,3),sigma)
    return g,A,(cv2.Sobel(g,cv2.CV_32F,1-i,i) for i in range(2))

def rims(im):
    """Circle proposals on the table plane with support and pixel centre."""
    top,A,grad=overhead(im)
    circles=cv2.HoughCircles(top,cv2.HOUGH_GRADIENT_ALT,1,12,None,100,.75,6,56)
    if circles is None:
        return []
    j,i = np.where(cv2.Canny(top, 20, 50))
    gx,gy = [g[j,i] for g in grad]
    g = np.hypot(gx,gy)+1
    out = []
    for a,b,r in circles[0]:
        # Closed-form circle fit to nearby, radially aligned edges.
        t,s = i-a,j-b
        d = np.hypot(t,s)
        use = (abs(d-r)<3) & (abs(t*gx+s*gy)>.92*g*d)
        t,s = t[use],s[use]
        if len(t)<12:
            continue
        x,y,z=np.linalg.lstsq(np.array([2*t,2*s,1+t*0]).T,t*t+s*s,None)[0]
        if hypot(x,y)>4:
            continue
        a,b,r = a+x,b+y,sqrt(z+x*x+y*y)
        t-=x
        s-=y
        near = abs(np.hypot(t,s)-r)<1.5
        # Reward arc coverage and discount strong edges crossing the opening.
        angle = np.arctan2(t[near],s[near])
        q = len(np.unique(np.floor(angle*12/pi)%24))/24
        q -= ((np.hypot(i-a,j-b)<.75*r) & (g>120)).sum()/(16*r)
        if q>=.6:
            (u,v),(w,_) = cv2.perspectiveTransform(np.array([[[a,b],[a+r,b]]]), np.linalg.inv(A))[0]
            if 0<=u<640 and 0<=v<480:
                u,v,r=map(float,(u,v,w-u))
                x,y=xy(u,v)
                out.append((x,y,xy(u+r,v)[0]-x,float(q),u,v))
    return sorted(out, key=lambda p:-p[3])

def pieces(im,minimum=90):
    for c in sorted(outlines(objects(im)),key=cv2.contourArea,reverse=True):
        m=cv2.moments(c)
        a=m['m00']
        if a>=minimum:yield m['m10']/a,m['m01']/a,c[:,0]

def cubes(im,distant=False):
    for u,v,c in pieces(im,66 if distant else 90):
        p=np.array(xy(*c.T))
        # In a rectified footprint one sees the top and two side faces.
        mid=(p.min(1)+p.max(1))/2
        w=np.ptp(p,1)/(1+abs(mid+RAY)/.543)
        small=distant and cv2.contourArea(c)<90
        if .018<w.min() and w.max()<min(.031 if small else .055,w.min()*1.25):
            d=w.mean()+.001
            x,y=xy(u,v,.011) if small else plane_xy(mid,d/1.086)
            yield x,y,d

def blocks(im):
    prior=np.median([p[2] for p in cubes(im)] or [.033])
    a,b=[np.minimum(135,abs(g).max(2)) for g in overhead(im,True)[2]]
    scores=np.zeros_like(a)
    sides=scores.copy()
    for r in range(8,16):
        w=r*2/650
        d=w/(1+w/.543)
        delta=abs(d-prior)
        if delta>.008:continue
        k=2*r-4
        lines=cv2.boxFilter(b,-1,(k,1)),cv2.boxFilter(a,-1,(1,k))
        A=np.stack([np.roll(src,i*r,ax) for ax,src in enumerate(lines) for i in (-1,1)])
        v=A.mean(0)+.33*A.min(0)-delta*2600
        sel=v>scores
        scores[sel]=v[sel]
        sides[sel]=d
    y,x=np.where((scores>=95)&(scores==cv2.dilate(scores,np.ones((23,23),np.uint8))))
    out=[]
    for i,j in zip(x,y):
        if not (20<i<700 and 30<j<385):continue
        d=sides[j,i]
        scale=1-d/.543
        a=(i-360)/650*scale
        b=((j-264)/650+.41)*scale-.41
        out.append(tuple(map(float,(a,b,d,scores[j,i]))))
    q=group(out,3,True)[1]
    if q:
        d=np.median([p[2] for p in q])+.001
        return [(x,y,d) for x,y,w,s in q]
    return q

def group(points,n=3,roof=False):
    # Hypothesize a scale from each visible object. Match equal-size solids
    # or a regular size series, always excluding occupied footprints.
    # The fourth coordinate is edge support or apparent elongation.
    series=n==5
    if roof or len(points)>n:
        points=sorted(points,key=lambda p:(p[3],p),reverse=True)
    best,found=99,[]
    for anchor in points:
        q=[]
        for k in range(n):
            def price(p):
                gap=abs(p[2]/anchor[2]-1+(k/6 if series else 0))
                return gap+(.1*abs(p[3]-anchor[3]) if series else -.005*p[3])
            p=min((a for a in points if all(gap_xy(a,b)>.45*(a[2]+b[2]) for b in q)),
                  key=price,default=None)
            if not p: break
            q.append(p)
        else:
            _,_,d,a=zip(*q)
            error=abs(np.sort(d)/max(d)-(np.arange(2,7)/6 if series else 1))
            cost=sum(error)+(.4*np.std(a) if series else -.005*sum(a))
            if max(error)<.125 and cost<best:
                best,found=cost,sorted(q,key=points.index)
    return best,found

def dishes(im,retry=False):
    q=[(x,y,2*r,0) for x,y,r,*_ in rims(im) if .046<r<.11]
    if len(q)!=3 or np.ptp([p[2] for p in q])>=.022:
        found=[]
        for u,v,c in pieces(im,640):
            p=metric32(*(c.T+.5))
            along=cv2.minEnclosingCircle(p)[0]+RAY
            along/=hypot(*along)
            cross=perp(along)
            l=p@cross
            d=np.ptp(l)
            if .09<d<.22:
                x,y=along*((p@along).max()-d/2)+cross*span_center(l)
                p=(x,y,d,0)
                best=min(q,key=lambda a:gap_xy(a,p)+abs(a[2]-d)/2,default=None)
                found.append(best if best and gap_xy(best,p)<.011 and abs(best[2]-d)<.016 else p)
        if len(found)>=min(len(q),3):
            q=found
    for x,y,d,_ in (q if retry else group(q)[1]):
        f=1-.31*d/.543
        yield f*x,f*(y+.41)-.41,d*f/2

def doll_shape(c):
    p=metric(*(c.T+.5))+RAY
    o=(p.min(0)+p.max(0))/2
    r=max(.1,hypot(*o))
    e=o/r
    w=np.ptp(p@perp(e))
    h=np.ptp(p@e)
    if .022<w<.166 and .84*w<h<3.6*w:
        return *o,w,(h/w-1)/r

def cuts(im):
    h,s,v=hsv(im)
    # Estimate whether the tabletop itself reaches the yellow part of
    # the spectrum. In that lighting demand stronger chroma or contrast.
    amber=(h>11)&(h<23)&(s>44)&(v>91)&(v<182)
    cast=amber[155:314,85:555].mean()>.08
    if cast:
        mask=((h>=19)&(v>180)&(s>110))|((h>24)&(s>90))|(h<3)|(v<76)|((s<57)&(v>193))
    else:
        mask=((h>=15)|(h<3)|((h>=12)&(v>150))|(v<66)|(s<35))
    mask=morph(morph(mask,2 if cast else 1),1,True)
    cs=[]
    for c,x,y,w,t in boxes(mask,False,True):
        if 9<w<138 and 9<t<130 and cv2.contourArea(c)>74 and 12<x<628-w and 135<y<383-t:
            a,b=xy(x+w/2,y+t/2)
            if abs(a)<.59 and -.36<b<.13:cs.append(c[:,0])
    # Candidate splits compete under the same family model as intact views.
    yield 0,cs
    if len(cs)!=4:return

    for k,c in enumerate(cs):
        # A beak or shoulder can hide a join from the convex hull.
        # Keep separated inward bends measured on a 14-sample chord.
        a=c-np.roll(c,14,0)
        b=np.roll(a,-14,0)
        bend=np.cross(a,b)/np.maximum(.1,np.linalg.norm(a+b,None,1))
        bend=np.convolve(bend,[.2,.6,.2],'same')
        points=[]
        for j in (-bend).argsort():
            if bend[j]<1.8 or len(points)>=8:break
            if all(gap_xy(c[j],c[i])>7 for i in points):points.append(j)
        for n,i in enumerate(points):
            for j in points[:n]:
                size=len(c)
                span=(j-i)%size
                if not 21<span<size-21:continue
                side=(np.arange(size)-i)%size<span
                yield .001*gap_xy(c[i],c[j]),cs[:k]+cs[k+1:]+[c[side],c[~side]]

def dolls(im,retry=False):
    best=99
    parts=[]
    for penalty,cs in cuts(im):
        q=[p for p in map(doll_shape,cs) if p]
        if retry and not penalty and len(q)<=5:
            parts=q
            continue
        score,q=group(q,5)
        if score+penalty<best:
            best,parts=score+penalty,q
    if parts:
        tall=np.median([p[3] for p in parts])>1.9
        for x,y,w,a in parts:
            d=w/(1+1.3*w)
            if .021<d<.13:
                x,y=np.array([x,y])*(1-(1.76 if tall else 1.24)*d)-RAY
                yield d,x,y,(.77 if tall else .93)*d,0,min(.072,.65*d)

def notches(c,ordered=False):
    hull=cv2.convexHull(c,None,False,False)
    d=cv2.convexityDefects(c,np.sort(hull,0) if ordered else hull)
    return [] if d is None else d[:,0]

def fold(m,im):
    # The two deepest notches between sleeves and trunk define the fold axes.
    for hem in (False,True):
        c=max(outlines(objects(im),dense=True),key=cv2.contourArea,default=None)
        if c is None or cv2.contourArea(c)<4000: return
        p=metric(*c[:,0].T,.003)
        if not hem:
            try: d=notches(c)
            except cv2.error: return
            if len(d)<2: return
            a,b=sorted(p[d[d[:,3].argsort()[-2:],2]],key=lambda r:r[0])
            w=np.linalg.norm(b-a)/2
            if not .07<w<.19: return
            o=(a+b)/2
            x,y=(b-a)/(2*w)
            R=np.array([[x,y],[-y,x]])
        q=(p-o)@R.T
        arms=[]
        for s in (-1,1):
            # Average the supporting edge and inset the pinch into the cloth.
            r=q[abs(q[:,0])<1.3*w] if hem else q[s*q[:,0]>1.3*w]
            if not len(r): return
            v=r@[s,-1]
            u,h=r[v>v.max()-.015].mean(0)
            if hem:
                u-=s*.022
                a,b,t=(u,h+.004),(u+s*.005,q[:,1].max()-.012),pi/2
            else:
                a0=u-s*.006
                a,b,t=(a0,h+.006),(2*s*w-a0,h+.006),-pi/4
            (a,b)=np.array([a,b])@R+o
            arms.append((s,a,b,atan2(y,x)+s*t))
        def move(f,z,g,n,side=0,optional=False):
            q=[ik(s,*(a+f*(b-a)),z,t,g) for s,a,b,t in arms if not side or s==side]
            if not optional or None not in q:m(q[0] if side else q,n,side)
        move(0,.085,.64,22)
        move(0,.0125,.64,16)
        move(0,.0125,0,12)
        move(0,.0125,0,5)
        height=(.46 if hem else .38)*min(np.linalg.norm(b-a) for _,a,b,t in arms)
        for side in ((0,) if hem else (-1,1)):
            for angle in np.linspace(0,pi,79 if hem else 71)[1:]:
                f=.5-.5*cos(angle)
                move(f,.0125+.026*f+height*sin(angle),0,1,side)
            move(1,.0385,0,2,side,True)
            move(1,.0385,.64,9,side,True)
            for f in ((1,.25) if side<0 else (1,)):
                move(f,.105,.64,12,side)
        im=yield (m.take if hem else m.park)()

def pivot_pose(im,pad):
    # First match the T, then fit the outer box if support was clipped.
    z=.001 if pad else .016
    chroma=np.ptp(im,2)
    if pad:
        value=im.max(2)
        mask=(chroma<25)&(value>85)&(value<195)
    else:
        mask=objects(im)&(chroma>25)
    mask&=(abs(TABLE_X)<.58)&(abs(TABLE_Y)<.37)
    g=np.arange(-40,41)*.002

    def sample(z):
        u,v=uv(center[0]+g,center[1]+g[:,None],z)
        return cv2.remap(np.uint8(region),np.float32(u-.5),np.float32(v+0*u-.5),cv2.INTER_NEAREST)

    def rectangle(h,w):
        return f[h:,w:]-f[:-h,w:]-f[h:,:-w]+f[:-h,:-w]

    for box in (False,True):
        pose=None
        best=.026 if box else .74
        if box:mask=objects(im)&((chroma<25)==pad)
        for region,v,u in regions(mask,*((130,2200) if box else (135,1700))):
            p=metric(u+.5,v+.5,z)
            a,b=uv(*p.T)
            p=p[(region if box else mask)[b.astype(int),a.astype(int)]]
            if len(p)<100:continue
            center=p.mean(0)
            if box:
                c,w,h,t=long_side(np.float32(p),1)
                d=heading(t)
                # The centroid lies towards the crossbar. Point down the stem.
                if (center-c)@d>0:
                    t+=pi
                    d=-d
                x=(p-c)@d
                y=(p-c)@perp(d)
                e=abs(w-.082)+abs(h-.063)+abs(x.mean()+.011)
                e+=.1*((x>-.015)&(abs(y)>.012)).mean()
                if e<best:best,pose=e,np.array([*c,t])
                continue
            if abs(p-center).max()>.11: continue
            # On a 2 mm grid, require support at the top and bottom of the prism.
            support=np.float32(sample(z)&sample(0))
            area=support.sum()
            if not 310<area<1030: continue
            for j in range(0,360,2):
                M=cv2.getRotationMatrix2D((40,40),j,1)
                f=cv2.integral(cv2.warpAffine(support,M,(81,81)))
                # Count pixels in a cap and adjoining stem at all offsets.
                cap=rectangle(30,10)[:,:-30]
                stem=rectangle(10,30)[10:-10,10:]
                _,hits,_,(u,v)=cv2.minMaxLoc(cap+stem)
                score=2*hits/(area+600)
                if score>best:
                    best=score
                    offset=[u-20.5,v-25.5]@M[:,:2]
                    pose=np.array([*(center+.002*offset),j*pi/180])
        if pose is not None:return pose

def turn_to(a,b):
    delta=b-a
    delta[2]=(delta[2]+pi)%(2*pi)-pi
    if hypot(*delta[:2])>=.006 or abs(delta[2])>=.09:return delta

def hinge_path(a,b,f,high):
    d=turn_to(a,b)
    if d is None:return
    for _,s in hands(a,a+f*d):
        def at(t,n,z=.015,g=.55):
            x,y,w=a+t*d
            return spin(s,x,y,z,g,n,w)
        u=np.linspace(0,1,16+int(f*max(hypot(*d[:2])*165,abs(d[2])*26)))
        path=[at(0,14,high),at(0,8)]
        path+=[at(t,1 if t else 7,.015,jaw(.014)) for t in ease(u,f)]
        path+=[at(f,6),at(f,8,high)]
        if joint_path(path) and aligned(path,None,3.13):return s,path

def pivot_path(a,b):
    delta=turn_to(a,b)
    if delta is None:return
    # Check both legs before committing to a change of hands. If the
    # midpoint is out of reach, approach the middle nearer the two bases.
    middle=a+.5*delta
    for high in (.08,.045):
        if direct:=hinge_path(a,b,1,high):return direct
        for via,f in ((middle,.5),(np.array([0,min(-.15,middle[1]),middle[2]]),1)):
            if hinge_path(via,b,1,high) and (first:=hinge_path(a,b if f<1 else via,f,high)):return first

def nudge(m,im):
    pad=pivot_pose(im,True)
    if pad is None: return
    for _ in range(2):
        a=pivot_pose(im,False)
        if a is None: return
        if not (plan:=pivot_path(a,pad)):return
        s,path=plan
        im=yield m.park(path,s)

def vessels(im):
    """Upright vessels as (x,y,height,rim radius,base radius,support) in metres."""
    # Along the projected vertical axis, the near silhouette ends one base radius past the foot.
    f=morph(objects(im),2)
    for x,y,R,q,u,v in rims(im):
        y+=.41
        d=hypot(x,y)
        if d<.1:continue
        def edge(s,t=0,gap=1):
            a,b=uv(x*(1-s/d)+y*t/d,y*(1-s/d)-x*t/d-.41)
            ray=visible(f,a,b)
            return np.argmax(np.convolve(ray,np.ones(gap),'valid')==0) if gap>1 else ray.argmin()
        def width(s):
            return .002*min(edge(s,k*np.arange(50)*.002) for k in (-1,1))
        offsets=np.arange(150)*.003
        l=.003*edge(offsets)
        w=width(l-.04)
        # A printed label can split the silhouette. The rim still gives
        # a width estimate for a straight-sided cup.
        e=.003*edge(-offsets)
        straight=.75*R<e<1.3*R
        if w<.6*R and straight:
            w=.93*R
        z=.543*(l-w)/d
        # A label can also interrupt the ray down the front wall. For
        # a supported rim, require sustained background past the foot.
        if z<.03 and q>.8 and straight and .02<R<.06:
            foot=.003*edge(offsets,0,round(.8*R/.003))
            if l<foot<min(4*R,d):
                # Straight walls imply w=R*(1-z/.543) at the foot.
                z=.543*(foot-R)/(d-R)
                w=R*(1-z/.543)
        if .03<z<.32 and .01<w<.09:
            X,Y=xy(u,v,z)
            yield X,Y,z,R*(1-z/.543),w,q
            # A shoulder ring or collar can survive when the mouth is
            # missed. Follow its axis up to a narrower terminal section.
            if e>max(.06,2*R):
                t=width(.04-e)
                h=.543*(l-w+e-.9*t)/(d+e-.9*t)
                r=t*(1-h/.543)
                if .009<r<.65*w and .15<h<.32:
                    yield X,Y,h,r,w,.65*q

def pads(im):
    # Keep rims supported by a row of similar circles. A separate silhouette
    # center recovers isolated discs whose textured rims are too weak.
    circles=[xy(u,v,.003) for x,y,r,q,u,v in rims(im) if .034<r<.046]
    for u,v,c in pieces(im,300):
        p = metric32(*c.T,.003)
        area = cv2.contourArea(p)
        if not .0036 < area < .0065:
            continue
        _,radius = cv2.minEnclosingCircle(p)
        if area > .75*pi*radius**2:
            point = xy(u,v,.003)
            if all(gap_xy(point,p)>.025 for p in circles):
                circles.append(point)
    # A pad can be partly hidden. Extend a row one adjacent center at a time.
    rows = []
    for x,y in sorted(circles):
        prefix = max((row for row in rows
                      if .069 < x-row[-1][0] < .104 and abs(y-row[-1][1]) < .012),
                     key=len, default=[])
        rows.append(prefix+[(x,y)])
    best=max(rows,key=len,default=[])
    return best if len(best)>1 else []


def projected(c,z,offset=.5):
    # OpenCV stores integer image contours as N x 1 x 2. Offset can
    # be a patch origin or the half pixel used by silhouette fits.
    return metric32(*(c[:,0]+offset).T,z)

def stroke_candidates(im,mask):
    def digit():
        # Both brightness cuts share the primary contour frame.
        area=cv2.contourArea(outline)
        def local(c):
            return ((projected(c,.012,[u,v])-o)@t).T
        def holes(cut):
            found=[]
            for c in cut:
                a=cv2.contourArea(c,True)
                if a>max(3,.012*area):
                    dx,dy=local(c).mean(1)
                    if abs(dx)<.25*w and abs(dy)<.30*h:found.append((a,dy/h))
            return sorted(found,reverse=True)
        openings,exposed=map(holes,(contours,bright))
        for group in (openings,exposed):
            if group:
                size,dy=group[0]
                if any(a>.66*size and abs(dy-r)>.22 for a,r in group[1:]):return 8
        if openings:
            size,dy=openings[0]
            if np.ptp(x[y>.25*h])<.65*w and dy<.05:return 4
            if abs(dy)<.10 and size>.15*area:return 0
            if abs(dy)>.09 and ((not exposed and size>.08*area) or any(abs(dy-r)<.08 for a,r in exposed)):
                return 6 if dy<0 else 9
        if w<.55*h:return 1

        # Retry shallow notches with the brighter cut. Index sides
        # left and right by the sign of the midpoint.
        for cut in (contours,bright):
            c=max(cut,key=cv2.contourArea)
            sides=[(0,0)]*2
            if len(c)>3:
                a,b=local(c)
                for j,k,l,depth in notches(c,True):
                    if abs(b[l])<=.38*h:
                        side=int(a[j]+a[k]>=0)
                        sides[side]=max(sides[side],(depth/256,b[l]))
            (left,ly),(right,ry)=sides
            if max(left,right)>=4.5:break
        if np.any((x<-.38*w)&(y>0)&(y<.18*h)) and right>max(4,.65*left) and ry>0:return 5
        if np.ptp(x[y<-.27*h])<.72*w:return 7
        if ly>0 and ry<0 and right>2.5:return 2
        return 3 if left>3 else None

    for labels,i,(u,v,w,h,n) in components(mask):
        if not 95<n<650:
            continue
        crop=np.s_[v:v+h,u:u+w]
        m=labels[crop]==i
        b=im[crop].sum(2)
        peak = np.percentile(b[m],90)
        # Remove shaded vertical walls at two brightness levels.
        contours,bright = [
            outlines(m&(b>=cut*peak),holes=True,dense=True)
            for cut in (.70,.86)
        ]
        outline=max(contours,key=cv2.contourArea)
        p=projected(outline,.012,[u,v])
        o,(w,h),a = cv2.minAreaRect(p)
        if w>h:w,h,a=h,w,a-90
        if not .035<h<.065 or w<.01:
            continue
        a *= pi/180
        t = np.column_stack(axes(a))
        x,y = ((p-o)@t).T
        d=digit()
        if d is None:
            continue
        # Pinch across a slender stem below the crossbar.
        if d in (1,7):
            p = p[y<h*.16]
            if len(p)<4:
                continue
            dx,dy = np.linalg.eigh(np.cov(p.T))[1][:,0]
            a = (atan2(dy,dx)+pi/2)%pi-pi/2
            t = np.column_stack(axes(a))
            o = o-.004*t[:,1]
            x,y = ((p-o)@t).T
        span = x[abs(y)<.006]
        if len(span)>1 and np.ptp(span)>.006:
            yield d,*(o+span_center(span,t[:,0])),.014,a,float(np.ptp(span))


def glyphs(im,goals):
    hue, saturation, value = hsv(im)
    # Recover saturated faces excluded by the shared wood hue filter.
    saturated=saturation>110
    mask=objects(im)|(morph(saturated&(value>200)&(hue>=4)&(hue<=13),1,True)>0)
    out = list(stroke_candidates(im,mask))
    if len(out)>=len(goals):return out
    # Separate saturated glyphs touching a much paler pad or a shadow.
    for candidate in stroke_candidates(im,mask&saturated):
        _,x,y,*_ = candidate
        if all(gap_xy((x,y),p[1:])>.028 for p in out):
            out.append(candidate)
    return out

def nest_box(c,empty=False):
    q=cv2.approxPolyDP(c,3,True)[:,0]
    a,b=q,np.roll(q,-1,0)
    # Visible endpoints of the front bottom edge, paired with the far rim.
    dx,dy=(b-a).T
    front=np.argmax((a[:,1]+b[:,1])/2-.3*abs(dy)+.25*abs(dx))
    back=np.argmax(-dx-.7*abs(dy))
    vertices=metric(*a.T)
    P=vertices[[front,(front+1)%len(a)]]
    Q=vertices[[(back+1)%len(a),back]]
    u,v=P[1]-P[0],Q[1]-Q[0]
    d=hypot(*u)
    back_length=hypot(*v)
    if not .12<d<.32 or back_length<d: return
    t=u/d
    # Matching real lengths convert the apparent scale ratio to rim height.
    height=.543*(1-d/back_length)
    if not .04<height<.17: return
    # Corners obscured by a flap shorten the fitted edge. Bound this noisy
    # scale estimate by the proportions of a shallow box.
    height=np.clip(height,.50*d,.58*d)
    # Once loaded, objects can obscure the front corners.
    if empty:
        # A single rounded corner can shorten the rear rim. A visible
        # vertical edge gives a second estimate from its ray displacement.
        # Prefer the higher rim when planning clearance.
        rays=vertices+RAY
        for foot in P+RAY:
            z=.543*(1-(rays@foot)/(rays*rays).sum(1))
            err=np.linalg.norm(rays*(1-z[:,None]/.543)-foot,axis=1)
            plausible=(err<.006)&(z>.45*d)&(z<.58*d)
            height=max(height,*z[plausible],0)
    q=Q.mean(0)
    q=q-(q+RAY)*height/.543
    p=P.mean(0)
    depth=(q-p)@perp(t)
    if .08<depth<.3:
        return (p+q)/2,t,d,depth,height

def nest_item(im,c,opening=0):
    j,i=np.where(cv2.drawContours(np.zeros(im.shape[:2],np.uint8),[c],0,1,-1))
    p=metric32(i,j)
    o,_,_,a=long_side(p)
    t,normal=axes(a)
    X=(p-o)@t
    core=abs(X)<.23*np.ptp(X)
    if core.sum()<10: return
    narrow=np.ptp(p[core]@normal)<.045
    if narrow:
        # A heavy head skews the rectangle. Fit the central handle instead.
        t=np.linalg.eigh(np.cov(p[core].T))[1][:,1]
        normal=perp(t)
    frame=np.array([t,normal]).T
    x,y=((p-o)@frame).T
    length=np.ptp(x)
    if not .085<length<.26: return
    mid=span_center(x)
    x=x-mid
    # Compare shoulders, away from a pointed nose or rounded heel.
    ends=[(x*s>.19*length) for s in (-1,1)]
    cross=np.ptp(y[core])
    counts=[-b.sum() for b in ends]
    if max(counts)>-5:return
    # Correct transverse extent and centroid for the visible near side.
    r=(o+RAY)/.543
    width=cross/(1+.70*abs(r@normal))
    height=width*(.95 if narrow else .75)
    center=o+t*mid+normal*(min(y[core])+max(y[core]))/2-r*height/2
    length-=height*abs(r@t)
    if not (.008<width<.084 and .07<length<.23): return
    if narrow:
        # Flared tools point toward the broad head, tapered ones toward
        # the thin tip. End width survives a chunky, dark handle.
        val=[np.ptp(y[b]) for b in ends]
        if max(val)<=max(.039,1.55*cross):val=counts
    else:
        # Locate a heel cavity or rear window on the upper surface. The
        # visible wall would bias the sample to one side on oblique views.
        face=plane_xy(p,.78*height/.543)-center
        u,v=(face@frame).T
        light=im[j,i].mean(1)
        bands=[(abs(v)<.22*width)&(u*s>.16*length)&(u*s<.4*length) for s in (-1,1)]
        val=[light[b].mean() for b in (bands if all(b.any() for b in bands) else ends)]
    sign=1 if val[1]>val[0] else -1
    z=max(.014,.48*height)
    pinch=.89*width
    if pinch>.060:
        points=plane_xy(p,.5*height/.543)
        along=(points-center)@t
        weight=np.maximum(.25,1-(along/(.55*length))**2)
        cov=np.cov(points.T,aweights=weight)-np.outer(r,r)*height**2/12
        axis=np.linalg.eigh(cov)[1][:,1]
        if abs(axis@t)>.94:t=np.sign(axis@t)*axis
        n=perp(t)
        margin=np.clip(.25*(opening-length),0,.006)
        offset=np.clip(np.average(along,weights=weight),-margin,margin)
        band=abs((points-center)@t-offset)<.014
        contact=.060
        if band.sum()>=8:
            low,high=np.percentile((points[band]-center)@n,[3,97])
            center=center+t*offset+n*(high+low)/2
            contact=np.clip(high-low-.75*height*abs(r@n),.048,.064)
        # Grip low on the supporting surface. Keep the full silhouette
        # width for the open approach, collision checks and slot spacing.
        z=.36*contact
        pinch=.89*contact
    angle=azimuth(sign*t)+pi/2
    return (*center,z,angle,pinch),width,length


def nest_scene(im):
    # Thin wooden shafts can disappear into the wood grain. Join the
    # smallest gaps first, stopping as soon as the set is complete.
    mask=objects(im)
    items=[]
    for radius in (0,2,4):
        contours=sorted(outlines(morph(mask,radius)),key=cv2.contourArea,reverse=True)
        if not contours: return
        box=nest_box(contours[0][:,0],True)
        if not box:continue
        found=[q for c in contours[1:] if cv2.contourArea(c)>=300 and (q:=nest_item(im,c,box[2]))]
        if len(found)>len(items):best,items=box,found
        if len(items)>=4:break
    if items:return best,items


def nest_path(side,src,dst,width,high,load=None):
    # A half-turn of BOTH wrist poses preserves the directed object axis.
    options=[]
    for turn in (0,pi):
        path=pick_path(side,src,dst,.89*width,high,.24,load or width,turn)
        if path:
            rolls=wrists(path)
            travel=abs(np.diff(rolls))
            if max(travel)<=pi:
                options.append((abs(rolls[0])+abs(rolls[-1])+sum(travel),path))
    if options:return ranked(options)[1]

def wrists(path):
    return [step[0][5] for step in path]

def sites(xs,ys):
    # Preserve the first candidate in a tie.
    return [(x,y) for x in xs for y in ys]


def disk_gap(p,obstacles,diameter=0):
    # Conservative disks for loads on the table and occupied destinations.
    return min(gap_xy(p,(x,y))-.5*(d+diameter) for d,x,y,*_ in obstacles)


def supports(objects,diameter,offset=0):
    # At a support, both arms may need the same contact. Account for
    # a radial rim grasp and the gap to the front of the table.
    for i,j in sites(range(-3,4),range(-8,-1)):
        x,y=point=i*.04,j*.04
        hand=.44-hypot(.3+abs(x),y+.45-offset)
        if hand<0:continue
        free=disk_gap(point,objects,diameter)
        yield min(free,hand,y+.39-diameter/2),point,free

def load_axes(a):
    # Long axis and jaw axis, in the same order as the footprint extents.
    t,n=axes(a)
    return np.array([-n,t])


def crossing(a,b):
    return a[0]*b[0]<0 and one_arm(a,b)>.495


def nest_clear(path,side,src,box):
    # Descend outside a nearby raised side flap, then move vertically
    # for the last few centimetres. Retrace this approach while lifting.
    center,t,length,depth,height=box
    a=src[3]
    delta=src[:2]-center
    across=delta@t
    # Include the projection of the open fingers and the outward bow
    # of a joint-interpolated descent. The wrist can clear the flap
    # while its far pad hooks the corner.
    normal=perp(t)
    (raised,_),(low,ticks),(closed,close)=path[:3]
    opening=raised[6]
    along=delta@normal
    jaw_axis=heading(a)
    reach=.054*opening*abs(normal@jaw_axis)
    if not length/2<abs(across)<length/2+.14 or abs(along)>depth/2+max(.065,reach+.050):
        return path
    # If the object lies near the front corner, skirt both edges. A
    # straight descent from park can drag the rear finger over the flap.
    shift=t*np.sign(across)*(length/2+.15-abs(across))
    if along < -depth/3:
        shift-=normal*(depth/2+.11+along)
    # At a front corner an open finger can sweep the flap before the
    # pads reach the object. Size the opening to the local cross section
    # and keep the wrist farther forward until the last descent.
    gap=-along-depth/2-reach
    side_gap=abs(across)-length/2-.055-.054*opening*abs(t@jaw_axis)
    if along < -depth/2 and max(gap,side_gap)<.030 and src[4]>.035:
        # Two 7 mm pads plus 6 mm spare on each side.
        opening=min(opening,(src[4]/.89+.026)/.108)
        shift-=normal*reach
    for angle in (a,a+pi):
        high=ik(side,*(src[:2]+shift),height+.125,angle,opening)
        near=ik(side,*src[:2],.053,angle,opening)
        if high and near and abs(near[5]-low[5])<=.5 and max(abs(high[5]-near[5]),abs(high[5]-path[4][0][5]))<pi:
            grip=closed[6]
            delta=raised[6]-grip
            if delta>.30:close=ceil(32*delta)
            pickup=grasp_cycle(near,low[:6]+[opening],grip,15 if opening<raised[6] else 10,ticks,close,6)
            return [(high,12)]+pickup+[(high[:6]+[grip],12)]+path[4:]
    return path


def nest_relay(side,path,box,length,src,stage):
    # Handoffs run below the tops of the flaps. Even with safe endpoints
    # the base rotation can swing the load over a corner. Sample the
    # joint-space arc. Raise just the loaded traverse when the centre
    # or an end of the load passes near an outward-leaning flap.
    center,t,L,depth,height=box
    n=perp(t)
    (up,_),(out,ticks)=path[-5:-3]
    for b,a,e,w,_,roll,_ in np.linspace(up,out,7)[1:-1]:
        r=arm_span(a,e,w)
        delta=[side*.3-r*sin(b),-.45+r*cos(b)]-center
        yaw=b-atan2(sin(roll)*sin(a-e-w),cos(roll))
        axis=load_axes(yaw)[0]
        points=delta+np.array([-.5,0,.5])[:,None]*length*axis
        dx=abs(points@t)-L/2-.055
        dy=abs(points@n)-depth/2
        if np.hypot(np.maximum(0,dx),np.maximum(0,dy)).min()>.045: continue
        high,over=[ik(side,*p[:2],height+.16,0,up[6]) for p in (src,stage)]
        if high and over:
            high[5],over[5]=up[5],out[5]
            path[-4:-3]=[(high,12),(over,ticks),(out,12)]
        break
    return path


def nest_room(stage,width,length,others):
    # When bounding circles overlap, check the oriented footprints.
    # Include open fingers in the stage rectangle.
    U=load_axes(stage[3])
    for pose,w,l in others:
        V=load_axes(pose[3])
        directions=np.vstack((U,V))
        gap=abs(directions@(np.subtract(stage[:2],pose[:2])))
        gap-=abs(directions@U.T)@[length/2,width/2+.018]
        gap-=abs(directions@V.T)@[l/2,max(.025,w/2)]
        if max(gap)<.012: return False
    return True


def nest_routes(items,box):
    center,t,length,depth,height=box
    receiver=1 if center[0]>0 else -1
    # Allocate lanes across the opening, widest pieces first. Leave the
    # narrower handles to rest across the first layer if the floor is full.
    layers=[[]]
    for item in sorted(items,key=lambda p:-p[1]):
        if item[1]>depth-.014 or item[2]>length+.012: continue
        row=layers[-1]
        if row and item[1]+sum(w+.012 for _,w,_ in row)>depth-.022:
            layers.append([])
        layers[-1].append(item)
    # A vacated source patch becomes available for subsequent handoffs.
    for level,row in enumerate(layers):
        gap=(depth-sum(w for _,w,_ in row))/(len(row)+1)
        offset=depth/2-gap
        for index,(src,w,L) in enumerate(row):
            # Carry long items along the opening. Put the first load
            # down on the empty floor, leaving space for the open pads.
            final=azimuth(t)-pi/2
            lane=offset-w/2
            offset-=w+gap
            release=height+(.031 if .89*w>.060 else .022)
            if L+.009<length:
                if not level and not index and .04<w<.067:
                    room=depth/2-(w+.024)/2-.012
                    if room>.018:
                        lane=np.clip(lane,-room,room)
                        release=.060
                elif level and row[0][1]<.035 and abs(lane)+w/2+.025<depth/2:
                    # A light handle can turn crosswise when it bounces
                    # off the previous layer. Guide it just below the rim.
                    release=height-.012
            dst=(*(center+perp(t)*lane),release,final)
            # Clear the two raised side flaps before turning over the opening.
            high=height+.148
            path=nest_path(receiver,src,dst,w,high)
            options=[]
            if not (path and cost(receiver,src)<.495):
                # The box and uncollected items share a disk clearance test.
                # Keep the oriented test for close approaches to smaller items.
                donor=-receiver
                others=[item for item in items if item[0]!=src]
                obstacles=[(.28,*center)]+[(l,*p[:2]) for p,_,l in others]
                for space,point,free in supports(obstacles,L):
                    tight=free<.008
                    if tight and (space+L/2<.02 or gap_xy(point,center)<.14+L/2+.008):
                        continue
                    for k in (0,1,-1,2):
                        stage=(*point,src[2],final+k*pi/2,src[4])
                        if tight and not nest_room(stage,w,L,others): continue
                        first=nest_path(donor,src,stage,w,.14)
                        if first and (second:=nest_path(receiver,stage,dst,w,high)):
                            options.append(((not tight,space-.025*abs(k)),first,stage,second))
            if options:
                _,first,stage,second=max(options,key=lambda p:p[0])
                leg=nest_clear(first,donor,src,box)
                if .89*w>.060:
                    leg=nest_pinch(leg,donor,src,w,L)
                yield donor,nest_relay(donor,leg,box,L,src,stage),None
                yield receiver,second,(stage,dst,w,L,high,True)
            elif path:
                yield receiver,path,(src,dst,w,L,high,False)
            if options or path: items.remove((src,w,L))

def nest_receive(im,stage,width,length,box=None):
    best=None
    def shapes():
        yield from (c for _,_,c in pieces(im,150))
        if not box or best or width>.035:return
        center,t,L,depth,_=box
        n=perp(t)
        delta=stage[:2]-center
        if delta@n>-depth/2-.035 or abs(delta@t)>L/2+length:return
        mask=objects(im)
        j,i=np.where(mask)
        cut=(metric(i,j)-center)@n>-depth/2-.018
        mask[j[cut],i[cut]]=0
        yield from (c for c in outlines(mask) if cv2.contourArea(c)>=150)
    for contour in shapes():
        if not (item:=nest_item(im,contour)):continue
        pose, w, span = item
        distance=gap_xy(stage,pose)
        u,v=w/width,span/length
        if distance>length/2+width or not (.6<u<1.5 and .6<v<1.4):continue
        turn=pose[3]-stage[3]
        delta=(turn+pi/2)%pi-pi/2
        if box:
            if width<.035 and .28*length<distance<.5*length and abs(v-1)<.10 and abs(u-1)<.15 and cos(turn)<-.90:delta=turn
            elif distance>.28*length or abs(delta)>.55:continue
        score = distance + abs(span-length) + 2*abs(width-w)
        if not best or score<best[0]:
            # The handoff supplies the front direction. The outline supplies
            # only a rotation modulo a half turn.
            pinch = min(stage[4],pose[4]) if box else stage[4]
            # A side view of a tall object can exaggerate its width.
            # If the parked view exposes a narrower section, carry
            # that lower contact and tighter closure into the second leg.
            z=stage[2]
            if not box and min(width,w)>.055 and pose[4]<pinch-.003:
                pinch=pose[4]
                z=min(z,pose[2])
            best = score, (*pose[:2], z, stage[3]+delta, pinch), w
    if best:return best[1:]


def nest_watch(im,box):
    # Retain the dimensions and update only a credible rigid displacement.
    # The route iterator shares these two vectors with the image loop.
    center,t,length,depth,height=box
    for _,_,c in pieces(im,4000):
        if not (other:=nest_box(c)):continue
        p,v,l,d,h=other
        shift=gap_xy(p,center)
        if abs(length-l)<.018 and abs(depth-d)<.028 and shift<.12 and t@v>.78:
            if shift>.009 or t@v<.998:center[:],t[:]=p,v
            return


def nest_pinch(path,side,src,width,length,retry=False,handoff=False):
    # Joint interpolation bows outwards even for a vertical move. Check
    # the last part of descent against the jaw clearance and handle length.
    if len(path)!=8: return path  # a flap detour already has a low waypoint
    up,low,closed,lift=path[:4]
    q=low[0]
    radius=arm_span(*(np.array(q)+.15*(np.array(up[0])-q))[1:4])
    bow=abs(radius-cost(side,src))
    spare=(.108*q[6]-.014-width)/2
    # A staged item has a fresh lateral observation and no neighbours.
    # A large lengthwise sweep can still roll it over a narrow end.
    if not retry and .89*width<=.060 and (handoff or bow*abs(sin(q[5]))<spare) and bow*abs(cos(q[5]))<.14*length:
        return path
    for yaw in (src[3],src[3]+pi):
        near=ik(side,*src[:2],.068,yaw,q[6])
        if near and abs(near[5]-q[5])<.5 and abs(near[5]-up[0][5])<pi:
            # Settle before closing. Keep the loaded lift vertical until
            # the item has cleared the table, then accelerate into carry.
            # A wide closure should not squeeze faster than a normal one.
            g=closed[0][6]
            return [up]+grasp_cycle(near,q,g,9,7,max(8,ceil(32*(q[6]-g))),7,2)+[lift]+path[4:]
    return path


def contact_frame(im,pose,z):
    axis,normal=load_axes(pose[3])
    j,i=np.where(objects(im))
    p=metric(i,j,z)-pose[:2]
    return axis,normal,p@axis,p@normal

def nest_handle(im,src,width,length):
    # Estimate the balance point from the material along a handle.
    # Sample the central plane, then approximate section area by the
    # square of the visible width. Keep the pinch on the shaft.
    axis,normal,x,y=contact_frame(im,src,.45*width)
    use=(abs(x)<length/2)&(abs(y)<.035)
    x,y=x[use],y[use]
    edges=np.linspace(-length/2,length/2,16)
    bins=np.digitize(x,edges)
    spans=np.array([np.ptp(y[bins==k]) if (bins==k).sum()>3 else 0 for k in range(1,16)])
    if np.count_nonzero(spans)<12: return
    shift=np.average((edges[:-1]+edges[1:])/2,weights=spans**2)
    if abs(shift)<.045*length: return
    shift=np.clip(shift,-.18*length,.18*length)
    band=abs(x-shift)<.009
    if band.sum()<10: return
    lo,hi=np.percentile(y[band],[3,97])
    if not .65*width<hi-lo<1.65*width or abs(hi+lo)>.012: return
    center=src[:2]+axis*shift+normal*((hi+lo)/2)
    return (*center,*src[2:4],src[4]-.003),shift


def nest_head(im,pose,width,length,box,offset,side):
    # A thin handle may sit below the pads. On a confirmed miss look
    # for a crosspiece with opposed contacts near its broad end.
    axis,normal,u,v=contact_frame(im,pose,.010)
    end=(u>.31*length)&(u<.56*length)&(abs(v)<.040)
    u,v=u[end],v[end]
    if len(v)<20: return
    lo,hi=np.percentile(v,[1,99])
    span=hi-lo
    if min(hi,-lo)<max(width,.017) or span>.071: return
    left,right=u[v<lo*.65],u[v>hi*.65]
    if min(len(left),len(right))<4: return
    left,right=map(np.median,(left,right))
    if abs(left-right)>.013: return
    shift,across=(left+right)/2,(hi+lo)/2
    point=pose[:2]+shift*axis+across*normal

    # Check space for the open fingers at pickup. Map both offsets into
    # the box frame so the handle still lands along the assigned lane.
    center,t,L,depth,height=box
    n=perp(t)
    delta=point-center
    reach=.054*min(1,jaw(.89*span)+.24)
    if max(abs(delta@t)-L/2,abs(delta@n)-depth/2)<reach+.010: return
    room=depth/2-span/2-.012
    if room<0 or shift>L/2-.016: return
    slot=center-t*shift+n*np.clip(offset-across,-room,room)
    src=(*point,.014,pose[3],.89*span)
    dst=(*slot,height+.022,azimuth(t)-pi/2)
    path=nest_path(side,src,dst,span,height+.148)
    if path: return path,src,dst,span


def pack_path(side,path,src,dst,width,length,box,handoff,balanced,loose,retry=False):
    opening=path[0][0][6]
    if not handoff:path=nest_clear(path,side,src,box)
    if retry and balanced and len(path)>8:path.insert(4,(path[3][0],2))
    path=nest_pinch(path,side,src,width,length,retry or balanced,handoff)
    # Swing into alignment in front of the opening, then cross the low lip.
    # This avoids dragging the heel of a long item over an upright side flap.
    center,t,L,depth,height=box
    front=center-perp(t)*(depth/2+.10)
    start,out=path[-5][0][5],path[-4][0]
    yaw=out[0]-atan2(sin(out[5])*cos(tool_pitch(out)),cos(out[5]))
    def via(p,z):
        return ik(side,*p[:2],height+z,yaw,out[6])
    if v:=via(front,.14):
        lo,hi=sorted((start,out[5]))
        v[5]=min(hi,max(lo,v[5]))
        path[-4:-3]=[(v,travel_time(front,src,12)),(out,travel_time(front,dst,14))]
        delta=src[:2]-center
        across=delta@t
        if out[6]>jaw(.035) and abs(across)>L/2+.09 and delta@perp(t)>-depth/2:
            corner=front+t*np.sign(across)*(L/2+.13)
            if bend:=via(corner,.145):
                bend[5]=.5*(start+v[5])
                path[-5:-4]=[(bend,travel_time(corner,src,15,100)),(v,22)]
    if dst[2]<height and (lip:=via(dst,.015)):
        closed,opened=path[-3:-1]
        if max(abs(lip[5]-out[5]),abs(lip[5]-closed[0][5]))<pi:
            gap=min(opened[0][-1],(width+.024)/.108)
            plan=grasp_cycle(lip,closed[0],gap,11,4,7,10,3)
            plan.insert(1,closed)
            path[-3:-1]=plan
    if not (balanced or loose or (not retry and path[0][0][6]<opening)):return path
    # Limit yaw acceleration on long wrist turns while the pads hold
    # the tool. Keep the low grasp still until the jaws have settled.
    grip=min(q[6] for q,_ in path)
    for i,((a,_),(b,n)) in enumerate(zip(path,path[1:]),1):
        if a[6]==b[6]==grip:
            turn=abs((b[0]-b[5])-(a[0]-a[5]))
            reach=max(abs(b[k]-a[k]) for k in (1,2,3))
            path[i]=(b,max(n,ceil(17*turn),ceil(15*reach)))
    return path


def pack(m,im):
    if not (scene:=nest_scene(im)):return
    box,items=scene
    center,t,L,depth,height=box
    m.spent=24
    missed=[]
    # One delivery format for initial pickups, reacquired handoffs and
    # confirmed misses. A rejected retry must not spend its reservation.
    def trips():
        yield from nest_routes(items,box)
        for side,src,w,length,offset in missed:
            if not (match:=nest_receive(im,src,w,length,box)):continue
            pose,width=match
            delta=pose[:2]-center
            n=perp(t)
            if abs(delta@t)<L/2+.05 and abs(delta@n)<depth/2+.04:continue
            head=width<.035 and nest_head(im,pose,width,length,box,offset,side)
            if head:
                path,pose,dst,width=head
            else:
                shift=.10*length if width<.035 else 0
                x,y,z,a,pinch=pose
                if width<.035:pinch-=.005
                pose=(x+shift*sin(a),y-shift*cos(a),max(.014,z-.004),a,pinch)
                gap=min(w,width)
                dst=(*(center+n*offset-t*shift),height+(.031 if .89*gap>.060 else .022),azimuth(t)-pi/2)
                path=nest_path(side,pose,dst,gap,height+.148,width)
            if path:yield side,path,(pose,dst,width,length,None,bool(head))

    for side,path,delivery in trips():
        retry=False
        if delivery:
            src,dst,w,length,high,handoff=delivery
            retry=high is None
            pickup=src
            loose=balanced=False
            if retry:
                balanced,handoff=handoff,False
            elif handoff:
                if (match:=nest_receive(im,src,w,length)) and (adjusted:=nest_path(side,match[0],dst,w,high)):
                    path=adjusted
                    loose=w>.055 and match[0][4]<src[4]-.003
                    src=pickup=match[0]
            elif w<.035:
                if (match:=nest_handle(im,src,w,length)) and (abs(match[1])>w or cos(src[3]-dst[3])<-.7):
                    pose,shift=match
                    target=(*(dst[:2]-shift*t),*dst[2:])
                    if adjusted:=nest_path(side,pose,target,w,high):
                        path,src,dst=adjusted,pose,target
                        balanced=True
            path=pack_path(side,path,src,dst,w,length,box,handoff,balanced,loose,retry)
            offset=(dst[:2]-center)@perp(t)
        if not (rows:=m.take(path,side,CLEAR,1300)):
            if retry:continue
            return
        im=yield rows
        if delivery:
            nest_watch(im,box)
            if not retry and nest_receive(im,pickup,w,length,box):
                missed.append((side,pickup,w,length,offset))

def span_center(x,direction=1):
    return direction*(x.max()+x.min())/2

def sweep_tools(im):
    # Both tools widen from a thin shaft. Orient their long axes by
    # comparing transverse spans near the two ends.
    pan=brush=None
    for _,_,c in pieces(im,500):
        p=metric32(*c.T,.015)
        _,w,h,a=long_side(p,1)
        if not .19<w<.36: continue
        d,t=axes(a)
        x,y=p@d,p@t
        if np.ptp(y[x<x.min()+.07])>np.ptp(y[x>x.max()-.07]):
            d,t=-d,-t
        poly=cv2.approxPolyDP(c,2.5,True)[:,0]
        if .14<h<.26:
            # The long straight lip lies on the table. The handle is
            # elevated, so project its silhouette at rim height.
            edge=metric(*poly.T)
            j=np.linalg.norm(edge-np.roll(edge,1,axis=0),axis=1).argmax()
            lip=(edge[j]+edge[j-1])/2
            dx,dy=edge[j]-edge[j-1]
            axis=np.array([-dy,dx])/hypot(dx,dy)
            if axis@d<0: axis=-axis
            q=metric(*c.T,.038)
            r=(lip-q)@axis
            length=r.max()
            if .22<length<.34:
                shaft=q[(length-r>.02)&(length-r<.09)]
                if len(shaft)<2: continue
                cross=perp(axis)
                lateral=(shaft-lip)@cross
                grip=lip-(length-.06)*axis+span_center(lateral,cross)
                # A far handle can be grasped nearer its neck to avoid
                # tilting the wrist at first contact.
                grip+=np.clip(cost(-1,grip)-.5,0,.034)*axis
                pan=grip,azimuth(axis),lip-grip
        elif .045<h<.13:
            start=(p@d).min()
            x=p@d-start
            shaft=p[(x>.022)&(x<.113)]@t
            if len(shaft)<2: continue
            grip=d*(start+.073)+span_center(shaft,t)
            # The working face is the far edge on the protruding side.
            q=metric(*poly.T,.015)
            y=(q-grip)@t
            if -y.min()>y.max(): t=-t
            score=(q-grip)@t
            j=(np.minimum(score,np.roll(score,1))+
               .5*abs((q-np.roll(q,1,axis=0))@d)).argmax()
            face=(q[j]+q[j-1])/2
            edge=q[j]-q[j-1]
            if edge@(-perp(t))<0: edge=-edge
            span=hypot(*edge)
            if .055<span<.14:
                brush=grip,azimuth(d),face-grip,azimuth(edge),span
    return pan,brush


def broom_turn(p,a):
    c,s=cos(a),sin(a)
    return np.array([[c,-s],[s,c]])@p


def scoop_brush(brush):
    # The shaft bends just before the bristles. Its narrow straight part
    # is about 15 degrees off the working edge, not the bounding box axis.
    p,w,off,edge=brush[:4]
    yaw=edge+.265
    yaw+=2*pi*round((w-yaw)/(2*pi))
    advance=.018*heading(yaw)
    return p+advance,yaw,off-advance,edge


def scoop_lane(pan,brush,blocks,setback=0):
    # Plan along the lip normal, grouping close transverse coordinates.
    # Near lanes first, keeping the handle over previously cleared space.
    best=float('inf')
    result=None
    for a in np.linspace(-.36,.6,25):
        d,t=axes(a)
        x,y=blocks@d,blocks@t
        mid=span_center(y)
        lip=(x.min()-.058-setback)*d+mid*t
        hold=lip-reach_at(pan,a)
        if cost(-1,hold)>.45 or cost(-1,hold+.064*d)>.464 or hold[1]<-.32: continue
        turn=(a+pi/2-brush[3]+pi)%(2*pi)-pi
        offset=broom_turn(brush[2],turn)
        order=y.argsort()
        for count in range(1,min(3,len(x))+1):
            gaps=np.diff(y[order])
            cuts=np.sort(gaps.argsort()[::-1][:count-1]+1)
            strokes=[]
            score=.035*abs(a)+.013*count+max(0,np.ptp(y)-.13)
            for group in np.split(order,cuts):
                lane=y[group]
                center=span_center(lane)
                start=(x[group].max()+.063)*d+center*t-offset
                end=lip+np.clip(center-mid,-.02,.02)*t-offset
                score+=max(0,np.ptp(lane)-.056)+.1*np.ptp(lane)
                strokes.append((start,end,x[group].min()-lip@d))
            if score>=best or any(not .12<cost(1,g)<.45 or g[1]<-.34
                                  for pair in strokes for g in pair[:2]): continue
            best=score
            result=lip,a,strokes,brush[1]+turn
    # When the blocks are far from the left base, bring the mouth closer
    # to the arm and lengthen the brush stroke instead.
    if result is None and setback<.16:
        return scoop_lane(pan,brush,blocks,setback+.08)
    return result


def gather_lip(im,lip,d,bearing=False):
    # Scan from inside the tray toward the table, ignoring the two corners.
    # A block touching the edge only contaminates some of the scan lines.
    x=np.arange(-.052,.055,.002)
    y=np.linspace(-.062,.062,25)
    seen=strip_samples(objects(im),lip,d,x,y,nearest=False)
    stop=np.argmax(~seen,axis=0)
    edge=x[stop[stop>4]]
    if len(edge)<12: return
    shift=float(np.median(edge))
    if not bearing: return shift
    slope=np.polyfit(y[stop>4],edge,1)[0]
    return shift,atan2(-slope,1)


def joint_path(commands):
    path=[]
    for step in commands:
        if step[0] is None:return
        path.append(step)
    return path

def spin(s,x,y,z,g,n,bearing,tilt=0):
    # A wrist can follow a bearing on the table or a direct roll about
    # a horizontal tool. Resolve the bend before applying that roll.
    q=ik(s,x,y,z,0,g,tilt)
    if q:q[5]=bearing if tilt else q[0]-bearing-pi/2
    return q,n

def together(left,right):
    return [((l,r),max(n,k)) for (l,n),(r,k) in zip(left,right)]



def aligned(path,start=None,limit=3.14):
    if not path:return
    r=wrists(path)
    shift=(-pi*round((max(r)+min(r))/(2*pi)) if start is None
           else pi*round((start[5]-r[0])/pi))
    for q,n in path:
        q[5]+=shift
        if abs(q[5])>limit:return
    return path


def cross_grip(s,p,z,d,across,pitch,g):
    # Downward tool tilted along d, with transverse jaws.
    return orient(s,(*p,z),[*(sin(pitch)*d),-cos(pitch)],[*across,0],g)

def hand(s,p,z,d,g,angle=0,vertical=False):
    horizontal,v=cos(angle),sin(angle)
    if vertical:horizontal,v=v,horizontal
    return orient(s,(*p,z),[*(d*horizontal),-v],(1 if vertical else -s)*np.array([*(d*v),horizontal]),g)

def scoop_path(side,points):
    # Each pose specifies the shaft bearing and its downward pitch.
    # Retain one continuous wrist branch even when the bearing crosses pi.
    path=[]
    for p,z,a,g,n,b in points:
        for sign in (1,-1):
            if b:
                d,t=axes(a)
                q=cross_grip(side,p,z,-d,-sign*t,b,g)
            else:q=ik(side,*p,z,a+sign*pi/2,g)
            if q:break
        else:return
        q[5]+=pi*round((q[0]-a-pi/2-q[5])/pi)
        path.append((q,n))
    return aligned(path)

def scoop_handoff(m,pan,brush):
    p,w,off,edge=brush
    stage=np.array([.055,-.333])
    yaw=w+(.10-edge+pi)%(2*pi)-pi
    # If the head starts beside the pan handle, slide away before lifting.
    # First retract toward the base, then clear the rim and blocks from above.
    avoid=[]
    if cost(-1,p)>.497:
        # Reach the handle nearer its butt, then draw it into the
        # vertical workspace on the table before trying to lift.
        p=p-.040*heading(w)
        base=np.array([-.3,-.45])
        p0=base+.425*(p-base)/cost(-1,p)
        avoid=[held(p0,.017,w,19)]
    elif hypot(*(pan[0]-p-off))<.19:
        delta=p-pan[0]
        p0=p+.075*delta/max(.001,hypot(*delta))
        avoid=[held(p0,.017,w,18)]
    else: p0=p
    for h in (.143,.10,.073,.048):
        if not ik(-1,*p0,h,tilt=0):continue
        first=put_down(p,.016,w,11,14,h,24)[::-1]
        lift=p0+.38*(np.array([-.25,-.25])-p0)
        carry=[held(p0,h,w,17),held(lift,.155,w,23),
               held(stage,.155,yaw,48)]+put_down(stage,.017,yaw,23,10,.103,14)
        if path:=scoop_path(-1,first+avoid+carry):
            m.follow(path,-1)
            return True


def dust_shaft(im,pan):
    # Estimate the pan's narrow straight shaft from transverse sections
    # at its measured elevation. Reject the hole and the flared ends.
    p,a,off=pan
    axis=heading(a)
    mouth=p+off
    x=np.linspace(-.259,-.188,49)
    y=np.arange(-.05,.051,.001)
    mask=strip_samples(objects(im),mouth,axis,x,y,.033)
    low=np.where(mask,y,np.inf).min(1)
    high=np.where(mask,y,-np.inf).max(1)
    valid=(high-low>.024)&(high-low<.044)
    return x[valid],(high[valid]+low[valid])/2,high[valid]-low[valid]


def lip_shaft(im,pan,retry=False):
    p,a,off=pan
    axis,cross=axes(a)
    mouth=p+off
    x,center,width=dust_shaft(im,pan)
    # At long reach a tilted wrist raises one pad. Descend farther,
    # with room for both pads to clear the shaft before closing.
    far=cost(-1,p)>.46
    z=.029 if retry or far else .033
    opening=.76 if far else .72
    fallback=(*pan,z,opening) if retry or far else (*pan,.034,.62)
    if len(x)<20: return fallback
    w,mid=np.polyfit(x,center,1)
    along=np.clip(-off@axis+retry*.013,-.241,-.192)
    delta=mid+w*along+off@cross
    if abs(w)>.10 or abs(delta)>.016: return fallback
    margin=.054*.62-.010-np.median(width)/2-abs(delta)
    # Preserve the original grasp when both jaws have adequate room.
    # Otherwise center on the shaft and widen on approach. Move the
    # second grasp toward the neck, away from the handle hole.
    if not retry and not far and margin>.002 and abs(w)<.03:
        return fallback
    grip=mouth+along*axis+(mid+w*along)*cross
    return grip,a+atan2(w,1),mouth-grip,z,opening


def held(p,z,a,n,b=0):
    return p,z,a,jaw(.019),n,b

def put_down(p,z,a,n,open_ticks=9,height=.108,ticks=15,opened=.62):
    return [held(p,z,a,n),(p,z,a,opened,open_ticks,0),(p,height,a,opened,ticks,0)]

def scoop_pick(tool,z,opened=.62,hover=.108):
    p,w=tool[:2]
    return put_down(p,z,w,11,15,hover,26,opened)[::-1]+[held(p,hover,w,18)]


def reach_at(tool,yaw):
    return broom_turn(tool[2],yaw-tool[1])

def pan_frame(pan,route):
    # The same lever arm determines the height through loading and settling.
    lip,a=route[:2]
    d=heading(a)
    offset=reach_at(pan,a)
    reach=offset@d
    pitch=.071
    return d,lip-offset,pitch,(1-cos(pitch))*reach,pan[3]+sin(pitch)*reach-.004

def scoop_plan(pan,brush,route,correction=0,target=None,slide=0,steer=True):
    # Both passes approach, load the tray and retract about the same
    # rigid grip. Start the corrective stroke from the current slide.
    lip,a,strokes,yaw=route
    rest=strokes[-1][0]
    d,base,pitch,shift,z=pan_frame(pan,route)
    t=perp(d)
    hold=base+(shift+slide if target else shift)*d
    head=reach_at(brush,yaw)
    reach=brush[2]@heading(brush[1])
    left,right=[],[]
    if target:
        edge,far,center=target
        advance=next(x for x in (.037,.022,0) if not x or cost(-1,hold+x*d)<.458)
        begin=edge+(far+.061)*d+center*t-head
        stop=edge+(advance-min(.108,.118+(edge-lip)@d-slide))*d+np.clip(center*.55,-.037,.037)*t-head
        passes=[(begin,stop,advance)]
        n=58 if far>.14 else 42
    else:
        left=scoop_pick(pan,*pan[3:],.068 if cost(-1,pan[0])>.46 else .108)
        right=scoop_pick(brush,.016)
        passes=[]
        for i,(start,end,_) in enumerate(strokes):
            advance=min([.064]+[dist-.026 for _,_,dist in strokes[i+1:]])
            passes.append((start,end+(advance+correction-.097)*d,advance))
        n=71
    def tray(distance):return held(hold+distance*d,z,a,1,pitch)
    last=0
    for i,(start,stop,travel) in enumerate(passes):
        # One fixed working face normal per stroke. Rotate around the face
        # so the centre line through the block remains unchanged.
        bearing=yaw
        if steer:
            v=start-stop+correction*d
            bearing+=np.clip(atan2(v@t,v@d),-.48,.48)
            delta=head-reach_at(brush,bearing)
            start,stop=start+delta,stop+delta
        high,low=(25,15) if target else (37,18) if i else (39,19)
        right+=[held(start,.108,bearing,high),held(start,.016,bearing,low)]
        if target or i:left+=[tray(last)]*2
        else:left+=[held(hold,.108,a,39),held(hold,z,a,19,pitch)]
        for u in ramp(n):
            p=start+u*(stop-start)
            load=np.clip(1-((p-stop)@d)/.113,0,1)
            tilt=.24*load
            right.append(held(p,.016+.006*load+reach*sin(tilt),bearing,1,tilt))
            left.append(tray(last+(travel-last)*load))
        right+=[held(stop,right[-1][1],bearing,6,.24),held(stop,.108,bearing,14 if target else 19)]
        left+=[tray(travel)]*2
        last=travel
    gap=(rest+head-lip)@d-slide-advance
    rest=rest+max(0,.138-gap)*d
    right+=[held(rest,.108,yaw,24 if target else 36)]+put_down(rest,.017,yaw,18)
    finish=base+(slide+advance)*d
    left+=[left[-1]]+put_down(finish,pan[3],a,15)
    path=scoop_path(1,right)
    if steer and (not path or any(n==1 and max(abs(np.subtract(q[:6],prev[:6])))>.1
                                 for (prev,_),(q,n) in zip(path,path[1:]))):
        return scoop_plan(pan,brush,route,correction,target,slide,False)
    return scoop_path(-1,left),path,advance

def finish_blocks(im):
    return np.array([p[:2] for p in cubes(im,True) if p[2]<.032])


def finish_band(im,expected,d,settle=False,wide=False,span=None,second=False):
    # In a narrow strip at the mouth, look for vivid color or white
    # against the pale pan and the wood. Keep clusters of touching cubes.
    edge=gather_lip(im,expected,d,True)
    if edge is None and not settle:
        # A slipping pan can lag an entire commanded advance. Look back
        # one advance before concluding there is nothing left to brush.
        expected=expected-.064*d
        edge=gather_lip(im,expected,d,True)
    if edge is None: return
    shift,turn=edge
    lip=expected+shift*d
    # A skewed rim puts the corners at different depths. Measure cube
    # penetration perpendicular to the visible edge after the last pass.
    if settle and .2<abs(turn)<.55: d=broom_turn(d,turn)
    t=perp(d)
    # A side swipe can send a cube beyond the near-lip scan. Filter
    # for isolated square silhouettes to reject the raised brush.
    if wide:
        loose=[((p-lip)@d,(p-lip)@t) for p in finish_blocks(im)]
        far=[(x,y) for x,y in loose if .13<x<.32 and abs(y)<.18]
        if far:
            depth,lateral=max(far)
            return lip,depth+.015,lateral
    # The release check includes cubes barely inside the tray. Exclude
    # the resting brush and its bright bristles from this shorter strip.
    x=np.arange(-.060,.044,.0025) if settle else np.arange(-.036,.132,.0025)
    y=np.arange(-.092,.093,.0025)
    rgb=strip_samples(im,lip,d,x,y,.012)
    h,s,v=hsv(rgb)
    mask=(v>120)&((h<4)|(h>34)|((h>15)&(s>165))|((v>205)&(s<36)))
    seen=[]
    for _,i,j in regions(mask,26,730):
        if x[i].mean()>(-.033 if settle else -.018):
            seen.append((x[i].max(),y[j].min(),y[j].max(),(x[i]>0).mean()))
    if seen:
        reach,lo,hi,outside=np.array(seen).T
        # Two exposed corners can be farther apart than the bristles.
        # Ignore mostly seated groups. Clear the handle side first and
        # rescan before crossing to the other end of the opening.
        if span and reach.max()<.04:
            center=(lo+hi)/2
            ends=sorted((c,r) for c,r,f in zip(center,reach,outside) if f>.25)
            if ends and ends[-1][0]-ends[0][0]>span:
                c,r=ends[-1 if second else 0]
                return lip,r,c
        return lip,reach.max(),(lo.min()+hi.max())/2


def dust_check(im,source,lip,d):
    # Return a destination shift, a retry displacement or neither.
    # Verify the orientation too. A stationary oblique lip crossing
    # the desired opening can have a deceptively small median error.
    origin=source[0]+source[2]
    normal=heading(source[1])
    edge=gather_lip(im,lip,d,True)
    old=gather_lip(im,origin,normal)
    if edge:
        shift,turn=edge
        source_turn=atan2(d[0]*normal[1]-d[1]*normal[0],d@normal)
        if old is not None and abs(old)<.027 and abs(turn)>.26 and abs(turn-source_turn)<.15:
            return None,old
        if abs(shift)<.015 or old is None or abs(old)>.009: return shift,None
    # The hand can cover the original rim after a failed transfer.
    # Check for a shaft left behind when the pan should have moved clear.
    elif hypot(*(lip-origin))>.09:
        _,center,_=dust_shaft(im,source)
        if len(center)>=30 and abs(np.median(center))<.02: return None,0.
    return None,old if old is not None and abs(old)<=.018 else None


def sweep(m,im):
    pan,brush=sweep_tools(im)
    blocks=finish_blocks(im)
    if not pan or not brush or not len(blocks):return
    if not scoop_handoff(m,pan,scoop_brush(brush)): return
    # The allowance here excludes the initial arm clearing motion.
    m.spent=0
    im=yield m.park()
    for attempt in range(4):
        pan,brush=sweep_tools(im)
        if pan and brush and cost(1,brush[0])<.45 and .11<hypot(*brush[2])<.19: break
        if attempt==3: return
        im=yield m.take([(m.q,10)])
    updated=finish_blocks(im)
    if len(updated)==len(blocks): blocks=updated
    span=brush[4]
    brush=scoop_brush(brush)
    source=pan
    survey=im
    pan=lip_shaft(survey,source)
    route=scoop_lane(pan,brush,blocks)
    if not route:return
    left,right,slide=scoop_plan(pan,brush,route)
    if not (left and right):return
    im=yield m.take(together(left,right)[:6])
    lip,a=route[:2]
    d=heading(a)
    normal=heading(source[1])
    for attempt in range(2):
        correction,old=dust_check(im,source,lip,d)
        if correction is not None: break
        # Keep the right hand holding the brush in its ready position.
        # Lift the empty left hand and regrasp lower and nearer the neck.
        if not attempt:
            if old is None:
                correction=0
                break
            retry=lip_shaft(survey,source,True)
            retry=(retry[0]+old*normal,*retry[1:])
            again,_,_=scoop_plan(retry,brush,route)
            if again:
                path=[(left[4][0],13,-1)]+[(q,n,-1) for q,n in again[:6]]
                if rows:=m.take(path,0,None,950,together(again,right)[6:]):
                    pan,left=retry,again
                    im=yield rows
                    continue
        # A retry requires a confirmed destination. Set the broom down
        # when the pan is still absent or the second view is obscured.
        for pair,n in ((m.q,9),((left[4][0],right[4][0]),15)):
            m([[*q[:6],.62] for q in pair],n)
        yield m.take()
        return
    if correction:
        corrected=scoop_plan(pan,brush,route,correction)[:2]
        if all(corrected) and all(abs(path[5][0][5]-q[5])<.01
                                  for path,q in zip(corrected,m.q)):
            left,right=corrected
    im=yield m.take(together(left,right)[6:-3])
    expected=lip+(slide+correction)*d
    # Spend at most one correction on a distant cube, leaving the
    # second for the lip even if the outlier has not moved. Allow
    # 141 rows for the diagonal pass, 42 for release, 14 to park clear.
    for attempt in range(2):
        for width in (span,None):
            if not (target:=finish_band(im,expected,d,False,width is not None and not attempt and m.spent+197<=950,width,attempt)):break
            lpath,rpath,advance=scoop_plan(pan,brush,route,0,target,slide)
            if lpath and rpath:break
        else:break
        if not target:break
        # A new path can choose an equivalent wrist branch. Stay on the
        # one already holding the tool, including during the final release.
        if not all(aligned(p,q) for p,q in zip((lpath,rpath),m.q)):break
        steps=together(lpath,rpath)
        if not (rows:=m.take(steps[:-3],0,None,950,steps[-3:])):break
        left,right=lpath,rpath
        slide+=advance
        expected=target[0]+advance*d
        im=yield rows
    near=finish_band(im,expected,d,True)
    advance=near[1]+.024 if near and near[1]<.026 else 0
    if advance>0:
        _,base,pitch,_,height=pan_frame(pan,route)
        p=base+(slide+advance)*d
        path=scoop_path(-1,[held(p,height,a,18,pitch)]+put_down(p,pan[3],a,12))
        if aligned(path,m.q[0]):
            steps=[((path[0][0],right[-3][0]),path[0][1]),(*path[1],-1)]
            if rows:=m.take(steps+together(path[-2:],right[-2:]),0,None,950):
                yield rows
                return
    yield m.take(together(left,right)[-3:])

def toast_rim(im):
    # Fit either a common opening around a low divider, or two separate slots.
    holes=[]
    for o,w,h,a in panels(im.min(2)>155,650,.155,holes=True):
        o=np.array(o)
        if .085<h<.11 and .11<w<.14:
            return o,a,.029,.155,.135
        if .018<h<.038 and .14<w<.18:
            for other,b in holes:
                if abs(a-b)<.06 and .046<hypot(*(o-other))<.06:
                    # Reproject the two separate mouths to the taller rim.
                    # The low pad corner reaches about 5 mm toward the short lever.
                    center=(o+other)/2
                    return metric(*uv(*center,.155),.161),(a+b)/2,.026,.161,.115
            holes.append((o,a))

def toast_rack(im):
    # The repeating crust edges give the common bearing and first rail.
    gold=crust_mask(im,234,208,49)
    label=labels_for(im)
    counts=np.bincount(label[gold])
    if len(counts)<2 or max(counts[1:])<180: return
    v,u=np.where(gold&(label==1+counts[1:].argmax()))
    p=metric(u+.5,v+.5,.102).T
    angles=np.arange(-.6,.61,.01)
    x=np.array([np.cos(angles),np.sin(angles)]).T@p
    support=abs(np.exp(x*(2j*pi/.027)).mean(1))
    i=support.argmax()
    if support[i]<.15: return
    a=angles[i]
    across,along=axes(a)
    edge=np.quantile(x[i],.01)+.004
    line=along@p[:,abs(x[i]-edge)<.0055]
    if len(line)>50 and np.ptp(line)>.085:
        return edge*across+(np.quantile(line,.99)-.055)*along,a

def bread_pickup(im,rack,second,relay):
    base,a=rack
    x,y=axes(a)
    rail=np.linspace(-.042,.042,41)
    def gold(lines,strict=False):
        u,v=np.floor(uv(*np.moveaxis(lines,-1,0),.102)).astype(int)
        if u.min()<0 or v.min()<0 or u.max()>=640 or v.max()>=480:return np.zeros_like(u)
        return crust_mask(im[v,u],*((230,205,43) if strict else (221,190,40)))
    if relay:
        span=np.arange(.041,.097,.001)
        wide=gold(grid_xy(base,x,span,np.linspace(-.043,.045,45)),True)
        score=np.minimum(wide[:,:22].mean(1),wide[:,22:].mean(1))
        outer=span>=.068
        peak=score[outer].max()
        if peak>.75 and peak>score[~outer].max()+.15:
            return base+span[outer&(score>=.85*peak)].mean()*x,True
    span=np.arange(-.012,.0121,.001)
    for distance in (.055 if second else .08,0):
        p=base+distance*x
        score=gold(grid_xy(p,x,span,rail)).mean(1)
        peak=score.max()
        if peak<.6:continue
        if second and distance:
            p=p+span[score>.75*peak].mean()*x
            pads=np.array([-.017,0,.017])[:,None]+np.array([-.002,0,.002])
            strips=np.array([p,base])[:,None,None]+pads[:,:,None]*x
            l,c,r=gold(strips[:,:,:,None]+rail[:,None]*y).mean((2,3)).T
            clear=c-np.maximum(l,r)
            blocked=clear[0]<0 if relay else clear[0]<-.2 and c[0]<.7
            if blocked and clear[1]>.35 and c[1]>.8:p=base
        return p,False
    return None,False

def toast_flight(mouth,y,a,z,yaw,src,direct,pitch,offset=0,opened=.36):
    # The direction reverses on handoff; the slot frame stays fixed.
    dst=mouth+offset*y
    start=1 if direct else -1
    def pose(s,v,g):
        p,t,h=v
        x,y=axes(t)
        k=1 if direct else -s
        shift=-.014 if direct else (-.023 if s<0 else .016)
        return cross_grip(s,p+shift*y,h,k*y,k*x,pitch,g)

    def steps(segments):
        # A segment may start from rest, traverse an arc, or change the
        # grip in place. Only repeated stationary grips are optional.
        for s,v,g,n,*origin in segments:
            if v is None:
                yield CLEAR[0],n,s
            elif not origin or origin[0] is None:
                q=pose(s,v,g)
                if q or origin:yield q,n,s
            else:
                p,t,h=origin[0]
                b,r,w=v
                for f in np.arange(1,n+1)/n:
                    f=ease(f)
                    lift=1-(1-f)**3 if len(origin)>1 and origin[1] else f
                    yield pose(s,(p+f*(b-p),t+f*(r-t),h+lift*(w-h)),g),1,s

    top=src,yaw,.192 if direct else .205
    low=src,yaw,.080
    first=[(start,top,opened,30,None),(start,low,opened,36,top),
           (start,low,opened,5),(start,low,.09,16),(start,low,.09,7),(start,top,.09,48,low)]
    second=[]
    if not direct:
        exchange=np.array([0,-.255])
        handoff=exchange,-pi/2,.205
        high=exchange,-pi/2,.270
        first.append((-1,handoff,.09,98,top))
        # Establish contact, unload the donor, then finish closing.
        second=[(1,high,.56,28,None),(1,handoff,.56,21,high),
                (1,handoff,jaw(.006),17),(-1,handoff,jaw(.009),5),
                (1,handoff,.09,5),(-1,handoff,.52,10),(-1,high,.52,19,handoff),
                (-1,None,0,23),(1,high,.09,21,handoff)]
        top=high
        a-=pi
    pickup=joint_path(steps(first))
    if not pickup:return
    over=dst,a,z+.106
    second.append((1,over,.09,150 if direct else 100,top,direct))
    carry=joint_path(steps(second))
    if not carry:return
    def lower(adjust):
        aim=dst+adjust*y
        aligned=aim,a,z+.106
        insert=aim,a,z+.020
        slide=[(1,aligned,.09,24 if adjust>.014 else 18,over)] if adjust else []
        return joint_path(steps(slide+[(1,insert,.09,43,aligned),(1,insert,.09,6),
                                     (1,insert,.41,15),(1,aligned,.41,22,insert)]))
    if lower(0):return pickup,carry,lower

def slot_offset(im,mouth,x,y,z,d):
    # Locate the near lower corner before releasing the bread.
    u,v=np.rint(uv(*(mouth-.052*y),z+.026)).astype(int)
    if u<12 or u>=628 or v<18 or v>=462:return 0.
    j,i=np.where(crust_mask(im[v-18:v+18,u-12:u+12],211,160,20))
    if len(i)<20:return 0.
    tip=i[j>=j.max()-2]
    ray=metric(u-11.5+tip.mean(),v-18.5+j.max())+RAY
    L=mouth+RAY
    # Project into the slice's vertical plane. Bound depth with the known lift.
    if abs(ray@x)<.09:return 0.
    scale=np.clip((L@x)/(ray@x),(.543-z-.043)/.543,(.543-z-.018)/.543)
    relative=(scale*ray-L)@y
    shift=np.clip(-.052-relative,-.012,.014)
    # The visible corner can lie several mm off the center plane.
    # If it projects outside the shorter mouth and still grazes the lip
    # after alignment, center it using the nominal lift instead.
    front=((.543-z-.026)/.543*ray-L)@y
    if d>.028 and front<-.062 and front+shift<-.055:
        return min(-.051-front,.030)
    return shift

def slot_recovery(im,o,offset,x,y,z):
    contact=o+(offset+.003)*x
    # Look for exposed crust across the far half of the slot, projecting
    # to a plane 50 mm above the opening.
    gold=crust_mask(im,220,180,24)
    # Require bread at the proposed regrasp as well as the high edge.
    p=contact+.021*y
    i,j=np.rint(uv(*p,z+.044)).astype(int)
    if gold[j-3:j+4,i-4:i+5].sum()<32:return
    v,u=np.where(gold)
    delta=metric(u+.5,v+.5,z+.05)-o-offset*x
    if ((abs(delta@x)<.023)&(delta@y>.021)&(delta@y<.065)).sum()<=60:return


    # A slice caught on the front lip leans back into the slot. Grasp
    # above the divider, lift the low corner clear, then rotate upright.
    def steps(pitch):
        for dy,dz,turn,g,n in [
            (.021,.129,0,.55,27),(.021,.044,0,.55,20),
            (.021,.044,0,.09,15),(.021,.044,0,.09,5),
            (.023,.102,0,.09,19),(-.002,.109,.50,.09,24),
            (-.002,.026,.50,.09,26),(-.002,.026,.50,.41,14),
            (-.002,.121,.50,.41,18)]:
            p=contact+dy*y
            yield cross_grip(1,p,z+dz,y,x,pitch+turn,g),n
    for pitch in (.35,.50,.65):
        plan=joint_path(steps(pitch))
        if plan:return plan




def toast_shift(im):
    # In the side-on handoff view, back-project the visible crust endpoints
    # onto the front face. Its horizontal error becomes longitudinal at drop.
    crop=im[250:310,250:390]
    # The donor shadows one end. Recover the dim crust by chroma
    # if no bright contour spans the width of a whole slice.
    for gold in [crust_mask(crop,206,160,22),crust_mask(crop,156,118,27,14)]:
        for c in outlines(gold):
            if cv2.contourArea(c)<320:continue
            x,y=xy(*(c[:,0].T+250.5))
            line=x*.15/(y+.41)
            if .085<np.ptp(line)<.125:
                return np.clip(span_center(line),-.018,.018)
    return 0

def mug_ends(i,j,z):
    tips=[]
    for sign in (-1,1):
        near=sign*i>=(sign*i).max()-1
        tips.append(xy(i[near].mean(),j[near].mean(),z))
    return np.array(tips)


def mug_rack(im,lab):
    h,s,v=hsv(im)
    green=im[:,:,1]
    for mask in (morph((h>13)&(h<34)&(s>31)&(v>100),1,True),
                 morph((green>120)&(cv2.subtract(green,im[:,:,2])>20)),lab>0):
        for labels,k,(_,top,w,height,_) in components(mask):
            if height<120 or w<80:continue
            j,i=np.where(labels==k)
            upper=j<top+65
            high=mug_ends(i[upper],j[upper],.347)
            x,y=high.mean(0)
            use=(j>uv(x,y,.25)[1])&(j<uv(x,y,.10)[1])
            if use.sum()<30:continue
            low=mug_ends(i[use],j[use],.183)
            if np.linalg.norm(low-high,axis=1).max()>.012:continue
            x,y=low.mean(0)
            delta=(low[1]-low[0])/2
            length=hypot(*delta)
            if .075<length<.10 and visible((labels==k)|(lab>0),*uv(x,y,np.linspace(.13,.32,15))).mean()>=.8:
                yaw=azimuth(delta)
                z=.183
                return [(np.array([x,y,h]),length,*basis(t)) for h,t in ((z,yaw+pi),(z,yaw),(z+.082,yaw-pi/2))]

def mug_handles(im,lab):
    """Fit an upright wall to each silhouette and locate its projecting handle."""
    # Keep dark ceramics, thin handles and saturated edges omitted by the
    # shared mask. Reject isolated pixels and components touching the border.
    hue,sat,value=hsv(im)
    mask=(lab>0)|(value<65)|((value<100)&(hue>11))|(hue>14)|((hue<3)&(sat>100))
    circles=rims(im)
    mugs=list(mug_contours(mask,circles))
    # Dark edges can join a mug to the arm. Only fill vacant pegs, using
    # an independent rim vote and a separated silhouette for every addition.
    yield from mugs
    if len(mugs)>=3:return
    contrast=(value<65)|(cv2.cvtColor(im,cv2.COLOR_RGB2GRAY)>165)
    for clean in (contrast,(lab>0)&((value>=80)|(sat>=80)),((hue>14)|(hue<4))&(sat>64)):
        for mug in mug_contours(clean,circles,True):
            if all(gap_xy(mug,m)>m[3]+mug[3] for m in mugs):
                yield mug
                mugs.append(mug)
                if len(mugs)==3:return


def mug_contours(mask,circles,require_rim=False):
    mask=morph(mask)
    for contour,a,b,w,h in boxes(mask,False,True):
        if not (0<a<a+w<640 and 0<b<b+h<480 and 22<w<120 and 22<h<100):
            continue
        u,v=contour[:,0].T
        X,Y=xy(u,v)
        Y+=.41
        # Rectify to the table. The rim and foot project to two circles
        # whose centres are collinear with the camera's vertical axis.
        proposals=[(q,x,y+.41,r) for x,y,r,q,i,j in circles if a<=i<a+w and b<=j<b+h]
        if require_rim and not proposals:continue
        # A textured or dark rim can have no Hough support. Its interior
        # still contains a disk touching the far end of the silhouette.
        x,y=X.mean(),Y.mean()
        distance=hypot(x,y)
        if distance<.1:continue
        c,s=x/distance,y/distance
        rectified=np.column_stack(((X-x)*s-(Y-y)*c,-(Y-y)*s-(X-x)*c))
        poly,patch,dist=opening_map(rectified,500,80)
        j,i=divmod(np.argmax(dist-np.arange(160)[:,None]*.08),160)
        t,p=(i-80)*.002,(80-j)*.002
        if not require_rim:
            proposals.append((0,x+t*s+p*c,y-t*c+p*s,dist[j,i]*.002))
        for q,x,y,r in proposals:
            d=hypot(x,y)
            if d<.1 or not .024<r<.078:continue
            along=(X*x+Y*y)/d
            t=(X*y-Y*x)/d
            near=along.min()
            height=.543*(1-near/(d-r))
            # Reject rings on the table or the bottom of the mug. A
            # silhouette fit on a flared rim can underestimate the height.
            if not 0<height<.11 or (q and height<.024):continue
            height=np.clip(height,.052,.082)
            # On flared walls a rim-sized foot biases this estimate low.
            # Use both lower flanks to bound the correction.
            width=r
            if r*(1-height/.543)>.04:
                base=t[along<near+.025]
                width=min(base.max(),-base.min())
                estimate=.543*(1-(near+width)/d)
                height+=np.clip(estimate-height,0,.009)
            scale=1-height/.543
            r*=scale
            if not .022<r<.065:continue
            # At each contour point measure the distance outside a cylinder.
            extra=np.minimum.reduce([np.hypot(t*z,along*z-d*scale) for z in
                                     np.linspace(scale,1,10)])-r
            if np.median(abs(extra))>.009:continue
            # Opening with a disk removes thin handles while preserving
            # a rounded body, including bulging walls outside the rim.
            radius=round(390*r)
            disk=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*radius+1,)*2)
            body=cv2.morphologyEx(patch,cv2.MORPH_OPEN,disk)
            projected=cv2.distanceTransform(1-body,cv2.DIST_L2,5)
            protrusion=projected[tuple(poly.clip(0,159).T[::-1])]*.002
            salience=np.minimum(extra,.4*extra+protrusion)
            arc=np.median([np.roll(salience,k) for k in range(-2,3)],axis=0)
            arc[along<d-.72*height*d/.543]=0
            peak=arc.max()
            use=arc>max(.002,peak*.7)
            # When the handle is entirely hidden, assume it is behind the lip.
            angle=atan2(y,x)
            # Small cylinder fit errors can highlight a whole flank. A
            # weak cue needs a protrusion beyond the opened body as well.
            if use.sum()>=3 and (peak>.005 or np.median(protrusion[use])>.002):
                side=t[use].mean()
                front=along[use].mean()-d
                # Only the top of a handle pointing away is visible. When
                # it points sideways we observe the entire outside arc.
                depth=np.clip(abs(side)/(r+.025),0,1)
                factor=1-height*(.85-.32*depth**4)/.543
                angle-=atan2(side*factor,(front+d)*factor-d*scale)
            # A flared wall lets a vertical pinch rock between the ends
            # of the pads. Confirm a narrow foot from both its distance
            # to the rim centre and the width of its lower silhouette.
            foot=d*scale-near
            taper=0.
            if r>.04 and width<.75*r and .009<r-foot<.4*height:
                taper=min(.25,atan2(r-foot,height))
            yield x*scale,y*scale-.41,height,r,angle,taper
            break

up=np.array([0.,0.,1.])

def rotate_axes(a,u,v):
    c,s=cos(a),sin(a)
    return c*u-s*v,c*v+s*u

def mug_pose(side,q):
    # Predicted tool point and local tool/jaw axes from the interpolated
    # commands. The gripper can sweep well below its two endpoints.
    base,b,c,d,e,f,_=q
    lateral,forward=basis(base)
    angle=b-c-d
    axis,normal=rotate_axes(angle,forward,up)
    jaw,tool=rotate_axes(e,lateral,axis)
    finger=rotate_axes(f,jaw,normal)[0]
    reach=.02-.264*cos(b)+.245*cos(b-c)+.056*sin(b-c)
    height=.1005+.264*sin(b)-.245*sin(b-c)+.056*cos(b-c)
    point=[.3*side,-.45,height]+reach*forward+.0005*lateral+.06775*axis+.17395*tool
    return point,tool,finger

def mug_overfly(path,side,sign,h,r,waiting):
    # Guard the uncollected rims against the swept volume of the carried
    # mug. Estimate horizontal overlap and the height of its lowest edge.
    if not waiting:return
    arm=(side+1)//2
    for step in path[::3]:
        p,t,f=mug_pose(side,step[arm])
        centre=p+sign*r*f+(h/2-.012)*t
        bottom=centre[2]-h/2*abs(t[2])-r*hypot(*t[:2])
        if any(bottom<m[2]+.012 and gap_xy(centre,m)<r+m[3]+.012 for m in waiting):
            # Matched shoulder and wrist motion keeps tool orientation
            # fixed. Taper the lift to zero at both inspection and entry.
            for j,row in enumerate(path[:-1],1):
                row[arm,[1,3]]-=.16*sin(pi*j/len(path))**2
            break

def grasp_cycle(high,low,g=.14,approach=20,descent=12,close=10,rise=26,settle=0):
    # Approach, descend, change finger width, settle in contact and back out.
    fixed=low[:6]+[g]
    return [(high,approach),(low,descent),(fixed,close)]+[(fixed,settle)]*bool(settle)+[(high[:6]+[g],rise)]

def peg_distance(p,peg):
    # Preserve both scalar products and addition order for tied costs.
    o,_,d,_=peg
    return (p[0]-o[0])*d[0]+(p[1]-o[1])*d[1]

def mug_plan(mug,peg,s,turn):
    # Choose which finger goes inside once for the entire transfer.
    x,y,h,r,t,_=mug
    X,Y=x-r*cos(t),y-r*sin(t)
    options=[]
    gap=.52 if r>.04 else .45
    for sign in (1,-1):
        yaw=t if sign>0 else t+pi
        low,high=[ik(s,X,Y,z,yaw,gap) for z in (h-.012,h+.085)]
        if not low or not high or abs(high[5]-low[5])>pi or (tilt:=tool_pitch(low))>.28:continue
        if not (view:=mug_views(s,mug,high[5],sign)):continue
        spin,views=view
        if not (result:=mug_thread(s,peg,turn,sign,views[-1][0][5],mug_pair(h,r,[]))):continue
        score,delivery=result
        # Carrying a mug across the rack from inspection to entry risks
        # clipping another peg. Penalize starting behind the pole plane.
        _,p,f,tool,_=views[-1]
        centre=p+r*f+(.5*h-.012)*tool
        score+=8*max(0,-peg_distance(centre,peg)-.5*peg[1])
        # A hand reaching across the rack can hit the upright during the
        # initial swing from park, before reaching the mug.
        start=CLEAR[(s+1)//2]
        if any(gap_xy(mug_pose(s,start+u*(high-start))[0],peg[0])<.045 for u in np.linspace(.4,.95,12)):score+=1
        score+=4*tilt+cost(s,(X,Y))+.15*spin
        options.append((score,s,mug,turn,(high,low,views,sign,delivery)))
    return ranked(options)

def hang(m,im):
    lab=labels_for(im)
    pegs=mug_rack(im,lab)
    if not pegs:return
    mugs=list(mug_handles(im,lab))
    # Prefer complete assignments, then low tilt and small wrist turns.
    options=[[result for mug in mugs for side in (-1,1)
              for turn in turns if (result:=mug_plan(mug,peg,side,turn))]
             for peg,turns in zip(pegs,((-1,),(1,),(1,-1)))]

    def assign(i,used):
        if i==len(options):return 0,[]
        cost,plans=assign(i+1,used)
        for score,side,mug,turn,plan in options[i]:
            if mug in used:continue
            rest,tail=assign(i+1,used|{mug})
            if (value:=score-10+rest)<cost:
                peg=pegs[i]
                cost,plans=value,[(peg[0][2],peg_distance(mug,peg),side,plan,mug,peg,turn)]+tail
        return cost,plans
    # Large wrist rotations can extend a transfer. Reserve time for each
    # later grasp and both parks in episode(), keeping all path endpoints.
    def pace(path,tail=0):
        limit=remaining-reserve-tail
        n=len(path)
        if n<=limit:return path
        ticks=np.linspace(0,n-1,limit)
        return np.array([np.interp(ticks,np.arange(n),q) for q in zip(*path)]).T.tolist()

    occupied=[]
    # Cross the rack before placing the nearer mug. Front tier goes last.
    plans=sorted(assign(0,set())[1],key=lambda p:p[:2])
    # Reserve 15 extra steps per tapered wall, including a pause before
    # opening. Three transfers still fit in 800 steps with both parks.
    remaining=726+15*sum(p[4][5]>0 for p in plans)
    for i,(_,_,side,plan,mug,peg,turn) in enumerate(plans):
        reserve=220*(len(plans)-i-1)
        x,y,h,r,a,b=mug
        high,low,views,sign,delivery=plan
        if b:
            along=basis(a)[0]
            jaw,t=rotate_axes(b,along,-up)
            p=[x,y,h]-r*along+.012*t
            l,u=[orient(side,v,t,sign*jaw,.52) for v in (p,p+.097*up)]
            if l and u and abs(u[5]-views[0][0][5])<=pi:low,high=l,u
        m.follow(grasp_cycle(high,low),side)
        rays=[]
        images=[]
        for command,p,f,t,n in views:
            m(command,n,side)
            m(m.q,5)
            path=pace(m.take(),70 if images else 100)
            remaining-=len(path)
            seen=yield path
            images.append((seen,p,f,t,h,r))
            if line:=mug_sight(*images[-1]):rays.append(line)
        pivot=mug_pair(h,r,rays)
        if len(rays)<2 or not pivot[2] or min(p[0] for p,*_ in rays)<1.5*r:
            # Marks near the pinch or inconsistent across the pair can
            # imitate a hole. Require support in both views to replace it.
            extra=[mug_sight(*frame,im) for frame in images]
            if all(extra) and sum(ray[2] for ray in extra)>3:
                correction=mug_pair(h,r,extra,recovered=True)
                # Keep the path when the change is smaller than the
                # two-ray intersection tolerance.
                if correction and np.linalg.norm(np.subtract(correction,pivot))>.008:
                    pivot=correction
        if pivot[2]:
            pivot=mug_clearance(pivot,im,*images[-1][:4])
        approach=mug_thread(side,peg,turn,sign,m.q[(side+1)//2,5],pivot,occupied,pegs[2])
        for j,(q,n) in enumerate(approach[1] if approach else delivery):
            if b:
                if j==3:m(m.q,2)
                n+=(8,3,2,0,0)[j]
            m(q,n,side)
            if not j:
                mug_overfly(m.moves,side,sign,h,r,[p[4] for p in plans[i+1:]])
        path=pace(m.park())
        remaining-=len(path)
        clear=yield path
        pole,length,axis,_=peg
        u,v=map(round,uv(*(pole+(length-.018)*axis-.01*up)))
        if 13<=u<627 and 13<=v<467:
            roi=np.s_[v-13:v+14,u-13:u+14]
            if (cv2.absdiff(im[roi],clear[roi]).max(2)>32).mean()>.14:
                occupied.append(pole+.7*length*axis-.05*up)

def wrist_spin(wrist,path):
    return max(abs(np.diff([wrist]+wrists(path))))

def mug_views(s,mug,wrist,sign):
    # Present the grip at two elevations relative to the camera. The
    # second view faces the camera more directly and reduces parallax.
    x,_,_,r,*_=mug
    p=np.array([s*np.clip(s*x,.17,.34),-.215,.172])
    away=unit(np.array([p[0],p[1]+.41,0]))
    axis=np.array([away[1],-away[0],0])
    options=[]
    for f in (axis,-axis):
        views=[]
        for tilt,n in ((.12,29),(.74,16)):
            t=-sin(tilt)*away-[0,0,cos(tilt)]
            q=orient(s,p,t,sign*f,.14)
            if not q:continue
            u,v=uv(*(p+(2*r+.01)*f+.02*t))
            if 26<u<614 and 26<v<454:
                views.append((q,p,f,t,n))
        if len(views)!=2:continue
        spin=wrist_spin(wrist,views)
        if spin<pi:options.append((spin,views))
    return ranked(options)

def mug_pair(h,r,rays,recovered=False):
    # A single oblique image cannot resolve depth. In two views solve
    # the lateral offset by intersecting the rays in jaw coordinates.
    default=np.array([2*r+.002,.45*h-.004] if h<1.8*r else [2*r+.016,.45*h-.012])
    if not rays:return (*default,0.)
    p,k=rays[-1][:2]
    if len(rays)>1:
        q,l=rays[0][:2]
        diff=k-l
        if diff@diff>.06:
            d=(q-p)@diff/(diff@diff)
            # The opening of a short, flared mug can even sit above the
            # grip. Allow a larger correction for a corroborated silhouette.
            depth,gap,limit=(.037,.01,.05) if recovered else (.026,.008,.032)
            # A foreshortened loop shifts the apparent centre in one
            # view. If the closest point is too deep, try the shallowest
            # depth consistent with both rays before losing the estimate.
            if abs(d)>depth:
                residual=p-q+d*diff
                slack=gap*gap-residual@residual
                if slack>0:
                    d-=np.sign(d)*min(abs(d),sqrt(slack/(diff@diff)))
            centre=(p+q+d*(k+l))/2
            if (abs(d)<=depth and np.linalg.norm(p-q+d*diff)<=gap+1e-12 and
                    np.linalg.norm(centre-default)<limit):
                return (*centre,d)
    if recovered:return
    return *(default if np.linalg.norm(k)>.8 else default+np.clip(p-default,-.02,.02)),0.

def mug_thread(s,peg,turn,sign,wrist,pivot,occupied=(),front=None):
    # Keep the measured hole on the same rising line throughout entry.
    pole,L,radial,tangent=peg
    across,down,depth=pivot
    tangent=tangent*turn
    tip=pole+L*radial
    # Approximate the swivel of the handle about the centre of the cup.
    delta=atan2(depth,.6*across)
    options=[]
    for elevation in (.32,.16,0,-.16,-.32,-.48,-.64):
        # Rotate about the peg to clear the rack and improve reach.
        lean=sin(elevation)*radial-[0,0,cos(elevation)]
        for bank in (0,.16,.32,.48,.64,.8,.96,1.08,1.2,-.16,-.32):
            f,t=rotate_axes(bank,tangent,lean)
            f=rotate_axes(delta,f,np.cross(f,t))[0]
            grip=tip-across*f-down*t-depth*np.cross(f,t)
            points=[grip+d*(radial+[0,0,.39]) for d in (.047,0,-.03)]
            target=points[-1]
            path=joint_path((orient(s,p,t,sign*f,g),n) for p,g,n in (
                (points[0],.14,38),(points[1],.14,15),(target,.14,12),(target-.05*t,.45,12)))
            if not path or (spin:=wrist_spin(wrist,path))>pi:continue
            cost=(elevation-.35)**2+.4*bank*bank+.12*spin
            if front and pole[2]<front[0][2]:
                offset=target-(front[0]+front[1]*front[2])
                gap=np.linalg.norm(offset-np.clip(offset@t,.055,.174)*t)
                cost+=50*max(0,.022-gap)
            centre=target+.5*across*f+.02*t
            for obstacle in occupied:
                cost+=15*max(0,.115-np.linalg.norm(centre-obstacle))
            path.insert(-1,(path[-2][0][:6]+[.45],8))
            options.append((cost,path))
    return ranked(options)

def camera_in_hand(p,f,t):
    basis=np.array([f,t,np.cross(f,t)])
    return basis,basis@(EYE-p)

EYE=np.array([0.,-.41,.543])

def mug_sight(im,point,axis,tool,h,r,empty=None):
    # In the gripper frame each observed hole defines a ray. With the peg
    # normal as depth, the two coordinates across the peg are linear in depth.
    basis,origin=camera_in_hand(point,axis,tool)
    guess=np.array([2*r+.012,.45*h-.010])
    proposals=[]
    blurred=cv2.GaussianBlur(im,(3,3),.7)
    edge=cv2.Canny(blurred,35,100)
    _,s,v=hsv(im)
    masks=[objects(im),edge,cv2.Canny(im,55,110),
           cv2.Canny(s,50,100),cv2.Canny(v,40,100)]
    # Inside a loop the stationary table or rack shows through. Where the
    # original mug occluded that background, try colour boundaries as well.
    size,low,area_cap,penalty=32,-.033,140,100
    if empty is not None:
        diff=cv2.absdiff(empty,im).max(2)
        masks.extend([diff>20,diff>40,v>165,v>180,v>195,s>190])
        size,low,area_cap,penalty=40,-.055,120,65
    for mask in masks:
        for c,x,y,w,H in boxes(mask,True):
            area=cv2.contourArea(c,True)
            if min(w,H)<5 or max(w,H)>size or area<.3*w*H:continue
            u,v=x+(w-1)*.5,y+(H-1)*.5
            d=basis@(np.array([*xy(u,v),0])-EYE)
            if abs(d[2])<.12:continue
            slope=d[:2]/d[2]
            pivot=origin[:2]-slope*origin[2]
            dx,dy=pivot-guess
            if -.042<dx<.024 and low<dy<.043:
                proposals.append((pivot,slope,area))
    def score(line):
        p,k,a=line
        return sum(np.linalg.norm(q-p)<.005 for q,*_ in proposals)+.025*min(a,area_cap)-np.linalg.norm(p-guess)*penalty
    if proposals:
        best=max(proposals,key=score)
        value=score(best)
        if value>-.5:return *best[:2],value

def mug_clearance(pivot,empty,seen,p,f,t):
    # A narrow, tapered opening may have its bounding-box centre almost
    # on the inner wall. Rectify the second view onto the measured plane
    # and seek space for the peg, keeping the two-view estimate if clear.
    basis,origin=camera_in_hand(p,f,t)
    x,y=map(round,uv(*(p+basis.T@pivot)))
    if not (36<=x<=604 and 36<=y<=444):return pivot
    crop=np.s_[y-36:y+36,x-36:x+36]
    mask=cv2.absdiff(empty[crop],seen[crop]).max(2)>20
    for contour in outlines(mask,holes=True):
        if cv2.contourArea(contour,True)<=0 or cv2.pointPolygonTest(contour,(36,36),False)<0:
            continue
        u,v=contour[:,0].T
        X,Y=xy(u+x-36,v+y-36)
        rays=basis@np.array([X,Y+.41,np.full_like(X,-.543)])
        if np.min(abs(rays[2]))<.12:continue
        points=origin[:2,None]+rays[:2]*(pivot[2]-origin[2])/rays[2]
        _,_,gap=opening_map(points.T-pivot[:2],1000,40)
        if gap[40,40]>=8:break
        i,j=cv2.minMaxLoc(gap-.2*np.hypot(*np.indices(gap.shape)-40))[3]
        if gap[j,i]>=7 and hypot(i-40,j-40)<=7:
            return pivot[0]+.001*(i-40),pivot[1]+.001*(j-40),pivot[2]
    return pivot

def panels(mask,area,z,dense=False,holes=False):
    for c in outlines(mask,holes,dense):
        if cv2.contourArea(c,holes)>=area:
            yield long_side(projected(c,z),-1 if holes else -90.)

def crown_axis(im,base):
    # Rectify the wooden foot. The pole lies behind its centre and
    # the crown projects towards the front, along the short axis.
    if im is not None:
        for center,w,h,yaw in panels(np.all(im>[184,110,78],2),800,.021):
            if hypot(*(center-base))>.065:continue
            if .14<w<.205 and .065<h<.12 and abs(yaw)<pi/4:
                return center+.026*axes(yaw)[1],yaw
    return base,0

def desktop_transfer(m,base,arch,im):
    if base is None or arch is None:return
    base,yaw=crown_axis(im,base)
    def pitch_grip(s,p,z,angle,g,turn=None):
        return hand(s,p,z,np.array([0,1]) if turn is None else axes(turn)[1],g,angle,True)
    handoff=False
    if cost(-1,arch)>.462:
        mid=np.array([-.106,-.166])
        # Tilt the right wrist away from the keyboard on approach.
        for point,z,pitch,grip,n in (
            (arch,.115,.29,.45,22),(arch,.024,.29,.45,11),
            (arch,.024,.29,.13,8),(arch-[0,.033],.098,.18,.13,15),
            (mid,.098,0,.13,23),(mid,.025,0,.13,9),
            (mid,.025,0,.45,7),(mid,.098,0,.45,8)):
            q=pitch_grip(1,point,z,pitch,grip) if pitch else ik(1,*point,z,pi/2,grip)
            m(q,n,1)
        # Stage the left arm while withdrawing the right.
        ready=pitch_grip(-1,mid,.10,0,.67)
        partial=(.55*CLEAR[0]+.45*np.array(ready),CLEAR[1])
        if moves:=m.take((),0,partial):
            im=yield moves
            arch=worktop(im)[1]
            if arch is None or cost(-1,arch)>.465:return (yield m.park())
            handoff=True
    # The band starts flat. Pitch through a quarter turn to hang it vertically.
    def at(point,z,angle,grip,n,turn=0):
        m(pitch_grip(-1,point,z,angle,grip,turn),n,-1)
    at(arch,.10,0,.67,14 if handoff else 24)
    at(arch,.019,0,.61,12)
    at(arch,.019,0,.10,12)
    at(arch,.053,0,.10,9)
    forward=axes(yaw)[1]
    for a in ramp(58):
        center=arch*(1-a)+a*(base-.141*forward)
        at(center,.053+.28*a+.029*sin(pi*a),a*pi/2,.10,1,a*yaw)
    # Lower onto the crown without advancing towards the rear pole.
    # Opening shifts the supporting finger back by half the extra
    # jaw span times cos(pitch). Centre the stroke over the wood.
    pitch=pi/2-.19
    shift=.108*(.49-.10)*cos(pitch)/4
    at(base,.324,pi/2,.10,18,yaw)
    at(base-shift*forward,.305,pitch,.10,9,yaw)
    at(base+shift*forward,.303,pitch,.49,7,yaw)
    at(base-.035*forward,.301,pitch,.49,6,yaw)
    at(base-.152*forward,.310,pi/2,.49,13,yaw)
    moves=m.park()
    if moves or handoff:return (yield moves or m.park())

def orient(s,p,t,n,g):
    """Arbitrary normalized tool direction t and jaw direction n."""
    x,y,z=np.asarray(p)-[.3*s,-.45,.1005]-.17395*np.asarray(t)
    r=hypot(x,y)
    if r<.001:return
    r=sqrt(r*r-.0005**2)
    base=atan2(-x,y)+atan2(.0005,r)
    side,forward=basis(base)
    theta=atan2(-t[2],forward@t)
    rotation=asin(float(np.clip(side@t,-1,1)))
    axis=cos(theta)*forward-[0,0,sin(theta)]
    normal=-sin(theta)*forward-[0,0,cos(theta)]
    gap=rotate_axes(rotation,side,axis)[0]
    roll=atan2(normal@n,gap@n)
    return wrist(base,r-.02-.06775*cos(theta),z+.06775*sin(theta),theta,roll,g,rotation)

def worktop(im):
    # Key deck, dark riser and the arched band next to the cups.
    screen=None
    base=None
    arch=None
    black=(im.max(2)<65)
    for c,x,y,w,h in boxes(black,False,True):
        if 28<w<90 and 42<h<110 and .09<cv2.contourArea(c)/(w*h)<.34 and x>50:
            if y+h<225:
                bottom=c[:,0]
                base=metric(*bottom[bottom[:,1]>y+h-6].mean(0),.021)+[0,-.028]
    for u,v,c in pieces(im,900):
        x,y,w,h=cv2.boundingRect(c)
        if .56<w/h<1.55 and 52<w<134 and v>218 and y+h>242:
            top=c[c[:,1]<y+8]
            # An adjacent tall rail can touch one ear pad. Ignore a
            # narrow peak at the outside of a broad component.
            if top[:,0].mean()>x+.75*w:
                band=c[c[:,0]<x+.65*w]
                y=band[:,1].min()
                top=band[band[:,1]<y+8]
            if np.ptp(top[:,0])<8 or w<63:continue
            far=top[:,0].mean()
            rows=objects(im)[:,round(far)]
            edge=np.where(rows[y:y+30])[0]
            if len(edge):
                arch=metric(far,y+edge.mean(),.035)
    white=(im.min(2)>126)&(np.ptp(im,2)<68)
    white[:147]=False
    for c,x,y,w,h in boxes(white):
        if cv2.contourArea(c)>1280 and 65<w<120 and 143<y<205 and 235<x<405:
            p=projected(c,.061,0)
            center,a,b,angle=long_side(p)
            if not .152<a<.225 or b<.094:continue
            if abs(angle)>pi/4:continue
            screen=np.array(center),axes(angle)[1],a,b
    return base,arch,screen

def close_lid(m,screen):
    center,f,width,depth=screen
    hinge=center+.5*depth*f
    palm=.105
    # Approach from beyond the hinge and press the back of the display.
    def press(angle):
        point=hinge-palm*sin(angle)*f+.014*f
        height=.081+palm*cos(angle)+.042*max(0,-sin(angle))
        return ik(1,*point,height,0,.13)
    q=ik(1,*(hinge+.065*f),.233,0,.13)
    m(q,23,1)
    m(press(-.55),8,1)
    for a in np.linspace(-.55,pi/2,32):m(press(a),2,1)
    # Pull and retract are independently optional beyond the arc.
    point=hinge-palm*f+.014*f-.032*f
    for z,g in ((.088,.13),(.169,.32)):
        q=ik(1,*point,z,0,g)
        if q:m(q,14,1)
    if rows:=m.park():yield rows

def dock_target(im):
    edges=cv2.Canny(im,155,310)
    # The slotted stand has a pair of long parallel rails and a short foot.
    cands=[]
    for c,x,y,w,h in boxes(morph(edges,2)):
        if h<37 or h>95 or w>89 or not 370<x<555 or not 135<y<294:continue
        box=projected(c,.04,0)
        _,a,b,angle=long_side(box,90)
        if not .08<a<.175 or b<.021:continue
        t=heading(angle)
        if t[1]<0:t=-t
        # Only the near and left edges are on the thin metal foot.
        # Raised rails bias the opposite edges outwards by parallax.
        r=-perp(t)
        foot=metric(*(c[:,0].T+.5),.003)
        slot=(min(foot@r)+.027)*r+(min(foot@t)+.068)*t
        cands.append((abs(a-.128)+abs(b-.06),slot,t))
    if cands:return ranked(cands)[1:]

def edge_pose(im,screen):
    center,axis,width,depth=screen
    # Once closed, the two bright faces project almost to a rectangle.
    white=(im.min(2)>155)&(np.ptp(im,2)<60)
    for o,w,h,a in panels(white,1850,.082,True):
        if .8*width<w<1.15*width and .109<h<.17 and hypot(*(o-center))<.11:
            return np.array(o),axes(a)[1],w,h

def file_laptop(m,screen,dock):
    center,f,width,depth=screen
    lip=depth/2-.009
    front=center-lip*f
    slot,direction=dock
    across=perp(direction)
    slot=slot+.008*direction-.004*across
    left=np.array([-1.,0])
    pivot=np.array([-.017,-.211])
    receive=pivot-lip*left
    offer=pivot+lip*left
    def add(n,l,r):
        m((l,r),n)

    # Turn the offered computer in the horizontal plane. Keep the receiving
    # hand back until the left wrist has cleared its approach.
    wait=hand(1,receive-.032*left,.166,left,.58)
    q=CLEAR[1]
    approach=front-.05*f
    start=hand(-1,approach,.13,f,.49)
    withdraw=hand(-1,offer+.025*left,.166,-left,.56)
    if not (wait and start and withdraw) or abs(start[3])>2:return
    add(19,start,q)
    add(9,hand(-1,approach,.074,f,.49),q)
    add(14,hand(-1,front,.074,f,.49),q)
    add(10,hand(-1,front,.074,f,.13),q)
    for t in ramp(21,.092):
        add(1,hand(-1,front,.074+t,f,.13),q)
    for t in np.linspace(0,1,48)[1:]:
        a=ease(t)
        d=unit((1-a)*f-a*left)
        p=(front+lip*f)*(1-a)+pivot*a-lip*d
        add(1,hand(-1,p,.166,d,.13),q+ease(max(0,2*t-1))*(wait-q))
    l=hand(-1,offer,.166,-left,.13)
    add(12,l,hand(1,receive,.166,left,.57))
    q=hand(1,receive,.166,left,.125)
    add(9,l,q)
    add(7,hand(-1,offer,.166,-left,.56),q)
    add(8,withdraw,q)
    # Gripping the hinge allows the opposite edge to enter the slot first.
    for a in ramp(54):
        d=unit((1-a*a)*left+a*a*across)
        angle=a*pi/2
        p=receive*(1-a)+slot*a-a*.047*cos(angle)*d-[0,.023*sin(pi*a)]
        add(1,withdraw+a*(CLEAR[0]-withdraw),hand(1,p,.166+.027*a+.024*sin(a*pi),d,.125,angle))
    # Let the leading edge stop swinging above the rails before insertion.
    def lower(z,g,n):
        add(n,CLEAR[0],hand(1,slot,z,across,g,pi/2))
    lower(.193,.125,6)
    z=depth-.005
    for t in ramp(21,z-.193):
        lower(.193+t,.125,1)
    lower(z,.52,9)
    lower(.194,.52,8)
    yield m.take()

def store_gear(m,im):
    base,arch,screen=worktop(im)
    dock=dock_target(im)
    cleared=yield from desktop_transfer(m,base,arch,im)
    if cleared is not None:
        screen=worktop(cleared)[2] or screen
        dock=dock or dock_target(cleared)
    if not screen or not dock:return
    for path in close_lid(m,screen):
        im=yield path
    closed=edge_pose(im,screen)
    if closed:yield from file_laptop(m,closed,dock)



def toast(m,im):
    rim=toast_rim(im)
    rack=toast_rack(im)
    if not rim or not rack:return
    o,angle,d,z,distance=rim
    x,y=axes(angle)
    exchanged=False
    for slot in (1,-1):
        mouth=o+slot*d*x
        # Move the leading end out of the rack first, including on the
        # exchange route. Fall back to the opposite edge if it is hidden.
        p,wide=bread_pickup(im,rack,slot<0,exchanged)
        if p is None:return
        # At full reach a steep approach can deflect an upright slice.
        # Try the closer top-edge projection before changing hands.
        crust=metric(*uv(*p,.102),.122)
        start=crust if exchanged else p
        for direct,pitch,src in [(True,.55,start),(True,.70,start),
                                 (True,.70,crust),(False,.59,crust),
                                 (True,.82,start),(True,.92,start)]:
            # An isolated upright slice leaves room for a wider approach.
            args=mouth,y,angle,z,rack[1],src,direct,pitch
            plan=toast_flight(*args,0,.46 if wide else .36)
            if plan:break
        else:return
        exchanged=not direct
        pickup,carry,lower=plan
        view=yield m.take(pickup)
        if direct:
            correction=slot_offset((yield m.take(carry)),mouth,x,y,z,d)
        else:
            _,carry,lower=toast_flight(*args,toast_shift(view)) or plan
            m.follow(carry)
            correction=0
        descent=lower(correction)
        if not descent and correction>.014:descent=lower(.014)
        im=yield m.park(descent or lower(0))
        if direct:
            recovery=slot_recovery(im,o,slot*d,x,y,z)
            if recovery:
                im=yield m.park(recovery,1)

    # Keep the wrist in front of the housing along the vertical lever track.
    pitch,low,retreat=.79,.049,0
    if distance<.12:
        # Pitch the pad over the short tab without touching the housing.
        # Leave horizontally above the lower stop before lifting.
        pitch,distance,low,retreat=1.16,.122,.066,.038
    p=o-distance*y
    for i,z in cycle(.228,low,54,36):
        if i>=54 and retreat:
            f=(i-53)/36
            p=o-(distance+retreat*min(1,3*f))*y
            z=low+(.228-low)*max(0,1.5*f-.5)
        m(cross_grip(1,p,z,y,x,pitch,.16),28 if i==0 else 5 if i in (53,54) else 1,1)
    yield m.park()

def pour(m,im):
    V=list(vessels(im))
    B=[p for p in V if p[2]>max(.14,4*p[4]) and p[3]<.8*p[4]]
    if not B:return
    x,y,h,r,*_=max(B,key=lambda p:p[2]+.035*p[5])
    C=[p for p in V if p[3]>1.5*r and p[2]<.75*h and gap_xy(p,(x,y))>.085]
    if not C:return
    a,b,c,*_=max(C,key=lambda p:p[5])
    s=1 if x>0 else -1
    d,D=cost(s,(x,y)),cost(s,(a,b))
    if min(d,D)<.2:return
    g=jaw(1.8*r)
    z=h-.05
    o=.3*s
    # Side grasp, then pivot upstream of the rim to allow for the jet.
    path=[(x-.07*(x-o)/d,y-.07*(y+.45)/d,z,0,1,22),(x,y,z,0,1,14),
          (x,y,z,0,g,15),(x,y,z+c+.04,0,g,30)]
    for i,t in cycle(0,1,81,61):
        u=ease(t,-s*2.52)
        f=asin(.073*sin(u)/D)
        A=atan2(b+.45,a-o)+f
        H=c+.045+h*max(0,cos(u))**2-.05*cos(u)
        reach=D*cos(f)
        path.append((o+reach*cos(A),reach*sin(A)-.45,H,u,g,35 if not i else 21 if i==81 else 1))
    plan=[spin(s,x,y,z,j,n,u,1.5707) for x,y,z,u,j,n in path]
    yield m.take(plan+[(q,n) for (q,_),n in zip(plan[3::-1],(30,24,11,11))],s)


def stack(m,im):
    bowls='bowls' in m.text
    parts=list(dishes(im) if bowls else blocks(im))[:3]
    if len(parts)!=3:return
    d=np.median([p[2] for p in parts])
    def rank(p):
        return max(one_arm(p,q) for q in parts),p[1]
    base=min(parts,key=rank)
    # Test a new tower only when an original part is hard to reach.
    rim=.95*d if bowls else 0
    def reach(p):
        return max(one_arm((p[0],p[1]-rim),(x,y-.95*r if bowls else y))
                   for x,y,r in parts)
    if reach(base)>(.55 if bowls else .50):
        disks=[(2*r if bowls else r,x,y) for x,y,r in parts]
        slack,target,_=max(supports(disks,2*d if bowls else d,rim))
        if not bowls or slack>=.025 and reach(target)<reach(base)-.075:
            base=target
    first=len(base)!=2
    if first:parts.remove(base)
    retries=1+first
    for level,p in enumerate(sorted(parts,key=lambda p:-p[1]),first):
        if bowls:
            z,w,h=.52*d,.001,.072+.024*(level-1) if level else .006
            src=p[0],p[1]-.95*p[2],z,pi/2
            dst=base[0],base[1]-rim,z+h,pi/2
        else:
            w=d
            src=*p[:2],.017,0
            dst=*base[:2],.022+level*d,0
        for repeat in range(2):
            if not (rows:=m.transfer(src,dst,w)):break
            im=yield rows
            if repeat:
                retries-=1
                break
            if not retries:break
            for x,y,r in (dishes(im,True) if bowls else cubes(im)):
                if gap_xy((x,y),p)<d and gap_xy((x,y),base)>1.2*d:
                    if not bowls:w*=.87
                    src=x,y-.94*r if bowls else y,.44*d if bowls else .015,pi/2
                    break
            else:
                break

def doll_row(items):
    # Penalize placements near a body that has yet to move.
    best=-1
    for y,b in sites((-.145,-.205,-.28,-.105,-.31),(0,-.041,.041)):
        row=[(u*.118+b,y) for u in range(-2,3)]
        score=min(disk_gap(p,items[i+1:],items[i][0]) for i,p in enumerate(row[:-1]))
        score=min(.06,score)-3*max(0,.009-score)
        relays=[crossing(item[1:],p) for item,p in zip(items,row)]
        score-=.021*sum(relays)+.14*abs(y+.15)+.2*abs(b)
        if score>best:
            goals,passes,best=row,relays,score
    # Vacated sources can be reused. A completed placement blocks
    # the table until the entire row is finished.
    placed=[(item[0],*p) for item,p in zip(items,goals)]
    return goals,[max(supports(placed[:i]+items[i+1:],items[i][0]))[1] if needed else None
                  for i,needed in enumerate(passes)]

def arrange(m,im):
    number='number' in m.text
    if number:goals=pads(im)
    items=sorted(glyphs(im,goals) if number else dolls(im),reverse=number)
    if not number:
        if len(items)!=5:return
        goals,relays=doll_row(items)
    if len(items)!=len(goals):return
    for i,((key,x,y,z,a,w),(u,v)) in enumerate(zip(items,goals)):
        if hypot(x-u,y-v)<.015: continue
        start=(x,y,z,a)
        # Limit the turn on the way to the pad. A seven is held
        # across its diagonal stroke, not across its top bar.
        face=np.clip(a,-.38,.38) if number and key!=7 and .61<abs(a)<1.18 else a
        stops=[(u,v,z+.008,face)]
        if not number and relays[i]:
            # Put the load down in shared reach before switching hands.
            stops.insert(0,(*relays[i],z+.005,a))
        for b in stops:
            # A small off-center grip can twist when translating rapidly.
            pace=1.55 if number else 1.37 if key>.078 else 1
            # Keep both fingertips outside the shoulder on descent.
            tall=not number and z<.84*key
            narrow=tall and key>.054
            # Clear any taller body the load could cross, including the
            # first neighbor after changing hands.
            lift=.07 if number else .152 if narrow else .102
            # A short piece may also cross a tall neighbor before
            # changing hands. Check the swept footprint of that leg.
            if tall and not narrow:
                j,k=start[:2]
                dx,dy=b[0]-j,b[1]-k
                for r,u0,v0,*_ in items:
                    u0,v0=u0-j,v0-k
                    t=(u0*dx+v0*dy)/max(.001,dx*dx+dy*dy)
                    if r>.054 and .05<t<.95 and hypot(u0-t*dx,v0-t*dy)<.57*(key+r)+.016:
                        lift=.152
            if not (rows:=m.transfer(start,b,w,lift,pace,.45 if narrow else .24,6 if narrow else 26)):break
            im=yield rows
            if b!=stops[-1]:
                def score(p):return gap_xy(p[1:],b)+abs(key-p[0])
                landed=min(dolls(im,True),key=score,default=None)
                if not landed or score(landed)>.067:break
                start=*landed[1:3],z,a

def episode(text):
    m=Motion(text)
    image=yield m.park()
    for word,fn in [('stack',stack),('arrange',arrange),('fold',fold),('t-shaped',nudge),('pour',pour),
                    ('into the box',pack),('broom',sweep),('mugs',hang),('toaster',toast),('laptop',store_gear)]:
        if text.startswith(word) if fn in (stack,arrange) else word in text:
            if fn==store_gear:m.rate=8
            g=fn(m,image)
            image=None
            while True:
                try:path=g.send(image)
                except StopIteration:break
                if path is None:break
                for k in range(0,len(path),m.rate):
                    image=yield path[k:k+m.rate]
            break
    yield m.take((),0,REST)

def policy(rgb,instruction,memory):
    if memory is None:
        memory=episode(instruction.lower())
        rgb=None
    try:
        return memory.send(rgb),memory
    except StopIteration:
        return [],None
