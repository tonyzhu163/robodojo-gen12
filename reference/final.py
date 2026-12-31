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
    if not abs(c)<=1+1e-12*flat:return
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
    if side not in (-1, 1) or not 0 <= grip <= 1:return
    x, y, z = x - .3*side, y + .45, z - .1005
    # Joint 5 stays straight. Only its lateral offset breaks planarity.
    if (r:=x*x+y*y-.0005**2)<=0:return
    r=sqrt(r)
    base = atan2(-x, y) + atan2(.0005, r)
    r -= .02
    reach,tool=UPPER+FOREARM,.2417
    if tilt is None:
        tilt = 0
        if hypot(r, z + tool) > reach:
            if (d:=hypot(r,z))>reach+tool:return
            tilt = atan2(z, r) + asin(min(1, (d*d + tool**2 - reach**2)/(2*d*tool)))
    if not -pi/2<tilt<pi/2:return
    return wrist(base,r-tool*sin(tilt),z+tool*cos(tilt),tilt,atan2(sin(base-yaw),cos(base-yaw)*cos(tilt)),grip)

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
            if not (low:=ik(s,x,y,contact,angle,opened)):return
            pitch=tool_pitch(low)
            # 12.57 mm from the nominal tool point to the end of the pads.
            reach=.01257*cos(pitch)+(.054*opened-.007)*abs(sin(pitch)*sin(low[5]))
            if contact>=reach+.001:
                break
            if (contact:=reach+.0015)>z+.006:return
        else:
            return
        if not (high:=ik(s,x,y,over,angle,opened)):return
        poses+=high,low
    up,src,out,dst=poses
    if not load:
        _,turn=ranked((abs(up[5]+d)+abs(out[5]+d),d) for d in (-pi,0.,pi)
                      if all(abs(q[5]+d)<=3.14 for q in poses))
        for q in poses:q[5]+=turn
    if abs(up[5]-out[5])>pi+.01:
        return
    # Keep the approach opening when a narrower contact is visible.
    if load:g=min(g,jaw(a[4]))
    tall=max(load,w)>.055
    carry=travel_time(a,b,14,84) if tall or load else 14
    # A placement is a pickup in reverse, with its own timing.
    pinch,rise,release=(9,14,12) if tall else (6,9,8)
    return grasp_cycle(up,src,g,12,7,pinch,rise)+grasp_cycle(out,dst,g,8,6,release,carry)[::-1]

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
        goal[(side+1)//2 if side else ...]=q
        delta=goal-self.q
        n=max(n,ceil(abs(delta[:,:6]).max()*10))
        u=np.arange(1,n+1)[:,None,None]/n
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
        # Preserve endpoint and finger commands. The saved anchor supplies
        # the missing neighbor for the first interior acceleration.
        a=np.array([self.anchor,*actions[:n]])
        self.q=self.anchor=goal
        self.spent+=n
        if (a[:,:,6]<.4).any():
            wrists=a[:,:,:6]
            wrists[1:-1]+=np.diff(wrists,2,0)/4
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
            yield *(xy(u,v,.011) if small else plane_xy(mid,d/1.086)),d

def middle(points,k=2):
    # Only the silhouette prior consumes the default. Empty detections
    # yield no poses regardless of the unused size or aspect estimate.
    return np.median([p[k] for p in points] or [.033])

def blocks(im):
    prior=middle(cubes(im))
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
        # Each of the four sides should dominate the mean interior gradient.
        sel=(v>scores)&(cv2.boxFilter(a+b,-1,(k-2,)*2)<A.min(0))
        scores[sel]=v[sel]
        sides[sel]=d
    y,x=np.where((scores>=95)&(scores==cv2.dilate(scores,np.ones((23,23),np.uint8))))
    out=[]
    for i,j in zip(x,y):
        if 20<i<700 and 30<j<385:
            d=sides[j,i]
            scale=1-d/.543
            out.append(tuple(map(float,((i-360)/650*scale,
                                        ((j-264)/650+.41)*scale-.41,d,scores[j,i]))))
    q=group(out,3,True)[1]
    d=middle(q)+.001
    return [(x,y,d) for x,y,w,s in q]

def group(points,n=3,roof=False):
    # Hypothesize a scale from each visible object. Match equal-size solids
    # or a regular size series, always excluding occupied footprints.
    # The fourth coordinate is edge support or apparent elongation.
    series=n==5
    if roof or len(points)>n:
        points=sorted(points,key=lambda p:(p[3],p),reverse=True)
    best,found=99,[]
    for _,_,diameter,aspect in points:
        q=[]
        # Filtering cumulatively preserves the original order at a price tie.
        # Only the five-doll family drops one sixth in size per step.
        available=points
        for k in range(n):
            if not available:break
            p=min(available,key=lambda a:abs(a[2]/diameter-1+k*series/6)
                  +(.1*abs(a[3]-aspect) if series else -.005*a[3]))
            q.append(p)
            available=[a for a in available if gap_xy(a,p)>.45*(a[2]+p[2])]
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
                p=*(along*((p@along).max()-d/2)+cross*span_center(l)),d,0
                best=min(q,key=lambda a:gap_xy(a,p)+abs(a[2]-d)/2,default=p)
                found.append(best if gap_xy(best,p)<.011 and abs(best[2]-d)<.016 else p)
        if len(found)>=min(len(q),3):q=found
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
        n,mask=2,((h>=19)&(v>180)&(s>110))|((h>24)&(s>90))|(v<76)|((s<57)&(v>193))
    else:
        n,mask=1,(h>=15)|((h>=12)&(v>150))|(v<66)|(s<35)
    mask=morph(morph(mask|(h<3),n),1,True)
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
        size=len(c)
        for i in (-bend).argsort():
            if bend[i]<1.8 or len(points)>=8:break
            if any(gap_xy(c[i],c[j])<=7 for j in points):continue
            for j in points:
                span=(j-i)%size
                if 21<span<size-21:
                    side=(np.arange(size)-i)%size<span
                    yield .001*gap_xy(c[i],c[j]),cs[:k]+cs[k+1:]+[c[side],c[~side]]
            points.append(i)

def dolls(im,retry=False):
    best=99
    parts=[]
    for penalty,cs in cuts(im):
        q=list(filter(None,map(doll_shape,cs)))
        if retry and not penalty and len(q)<=5:parts=q
        else:
            score,q=group(q,5)
            score+=penalty
            if score<best:best,parts=score,q
    tall=middle(parts,3)>1.9
    for x,y,w,a in parts:
        d=w/(1+1.3*w)
        if .021<d<.13:
            yield d,*(np.array([x,y])*(1-(1.76 if tall else 1.24)*d)-RAY),(.77 if tall else .93)*d,0,min(.072,.65*d)

def notches(c,ordered=False):
    hull=cv2.convexHull(c,None,False,False)
    d=cv2.convexityDefects(c,np.sort(hull,0) if ordered else hull)
    return [] if d is None else d[:,0]

def fold(m,im):
    # The two deepest notches between sleeves and trunk define the fold axes.
    # Keep the phase-specific geometry and timing together. Zero side
    # advances both grippers on the same trajectory clock.
    for hem,inset,sink,tilt,lift,steps,sides in (
        (False,.006,.006,-pi/4,.38,71,(-1,1)),
        (True,.022,.004,pi/2,.46,79,(0,))):
        contours=outlines(objects(im),False,True)
        if not contours or cv2.contourArea(c:=max(contours,key=cv2.contourArea))<4000:return
        p=metric(*c[:,0].T,.003)
        if not hem:
            try:d=notches(c)
            except cv2.error:return
            if len(d)<2:return
            a,b=sorted(p[d[d[:,3].argsort()[-2:],2]],key=lambda r:r[0])
            # Use the whole notch separation throughout.
            d=b-a
            if not .14<(w:=np.linalg.norm(d))<.38:return
            o=(a+b)/2
            d/=w
            R=np.array([d,perp(d)])
        q=(p-o)@R.T
        arms=[]
        for s in (-1,1):
            # Average the supporting edge and inset the pinch into the cloth.
            r=q[abs(q[:,0])<.65*w if hem else s*q[:,0]>.65*w]
            if not len(r): return
            u,h=r[(v:=r@[s,-1])>v.max()-.015].mean(0)
            u-=s*inset
            h+=sink
            end=(u+s*.005,q[:,1].max()-.012) if hem else (s*w-u,h)
            a,b=np.array([(u,h),end])@R+o
            arms.append((s,a,b-a,azimuth(d)+s*tilt))
        side=0
        # With no height specified, attempt a release at the arc endpoint.
        # Only release commands may be skipped if either wrist is unreachable.
        # All commanded heights are strictly positive.
        def move(n,z=None,f=1,g=.64):
            q=[ik(s,*(a+f*delta),z or .0385,t,g) for s,a,delta,t in arms if s*side>=0]
            if z or None not in q:m(q[0] if side else q,n,side)
        move(22,.085,0)
        move(16,.0125,0)
        move(12,.0125,0,0)
        move(5,.0125,0,0)
        height=lift*min(np.linalg.norm(r[2]) for r in arms)
        for side in sides:
            for angle in np.linspace(0,pi,steps)[1:]:
                f=.5-.5*cos(angle)
                move(1,.0125+.026*f+height*sin(angle),f,0)
            move(2,g=0)
            move(9)
            for f in ((1,.25) if side<0 else (1,)):
                move(12,.105,f)
        im=yield (m.take if hem else m.park)()

def pivot_pose(im,pad):
    # First match the T, then fit the outer box if support was clipped.
    z=.001 if pad else .016
    chroma=np.ptp(im,2)
    mask=(chroma<25)&((value:=im.max(2))>85)&(value<195) if pad else objects(im)&(chroma>25)
    mask&=(abs(TABLE_X)<.58)&(abs(TABLE_Y)<.37)
    # Form both coordinate maps on the full grid, in (u,v) order.
    grid=np.mgrid[-40:41,-40:41][::-1]*.002
    def sample(z):
        return cv2.remap(np.uint8(region),*np.float32(np.array(uv(*(center[:,None,None]+grid),z))-.5),cv2.INTER_NEAREST)

    def rectangle(h,w):
        return f[h:,w:]-f[:-h,w:]-f[h:,:-w]+f[:-h,:-w]

    for box,best,lo,hi in ((False,.74,135,1700),(True,.026,130,2200)):
        pose=None
        if box:mask=objects(im)&((chroma<25)==pad)
        for region,v,u in regions(mask,lo,hi):
            p=metric(u+.5,v+.5,z)
            # Projecting from positive z down to the table contracts
            # image points toward the in-frame vertical vanishing point.
            p=p[visible(region if box else mask,*uv(*p.T),False)]
            if len(p)<100:continue
            center=p.mean(0)
            if box:
                c,w,h,t=long_side(np.float32(p),1)
                d,cross=axes(t)
                # The centroid lies towards the crossbar. Point down the stem.
                if (center-c)@d>0:
                    t+=pi
                    d=-d
                # Only the magnitude of the cross-axis projection is used.
                x,y=(p-c)@d,(p-c)@cross
                e=abs(w-.082)+abs(h-.063)+abs(x.mean()+.011)+.1*((x>-.015)&(abs(y)>.012)).mean()
                if e<best:best,pose=e,np.array([*c,t])
                continue
            if abs(p-center).max()>.11: continue
            # On a 2 mm grid, require support at the top and bottom of the prism.
            support=np.float32(sample(z)&sample(0))
            if not 310<(area:=support.sum())<1030:continue
            for j in range(0,360,2):
                M=cv2.getRotationMatrix2D((40,40),j,1)
                f=cv2.integral(cv2.warpAffine(support,M,(81,81)))
                # Count pixels in a cap and adjoining stem at all offsets.
                _,hits,_,(u,v)=cv2.minMaxLoc(rectangle(30,10)[:,:-30]+rectangle(10,30)[10:-10,10:])
                score=2*hits/(area+600)
                if score>best:
                    offset=[u-20.5,v-25.5]@M[:,:2]
                    best,pose=score,np.array([*(center+.002*offset),j*pi/180])
        if pose is not None:return pose

def turn_to(a,b):
    delta=b-a
    delta[2]=(delta[2]+pi)%(2*pi)-pi
    if hypot(*delta[:2])>=.006 or abs(delta[2])>=.09:return delta

def hinge_path(a,b,f,high):
    if (d:=turn_to(a,b)) is None:return
    for _,s in hands(a,a+f*d):
        def at(t,n,z=.015,g=.55):
            x,y,w=a+t*d
            return spin(s,x,y,z,g,n,w)
        u=np.linspace(0,1,16+int(f*max(hypot(*d[:2])*165,abs(d[2])*26)))
        path=[at(0,14,high),at(0,8),*(at(t,1 if t else 7,.015,jaw(.014)) for t in ease(u,f)),
              at(f,6),at(f,8,high)]
        if aligned(joint_path(path),None,3.13):return s,path

def pivot_path(a,b):
    if (delta:=turn_to(a,b)) is None:return
    # Check both legs before committing to a change of hands. If the
    # midpoint is out of reach, approach the middle nearer the two bases.
    middle=a+.5*delta
    for high in (.08,.045):
        if direct:=hinge_path(a,b,1,high):return direct
        for via,f in ((middle,.5),(np.array([0,min(-.15,middle[1]),middle[2]]),1)):
            if hinge_path(via,b,1,high) and (first:=hinge_path(a,b if f<1 else via,f,high)):return first

def nudge(m,im):
    if (pad:=pivot_pose(im,True)) is None:return
    for _ in range(2):
        if (a:=pivot_pose(im,False)) is None or not (plan:=pivot_path(a,pad)):return
        im=yield m.park(*plan[::-1])

def vessels(im):
    """Upright vessels as (x,y,height,rim radius,base radius,support) in metres."""
    # Along the projected vertical axis, the near silhouette ends one base radius past the foot.
    f=morph(objects(im),2)
    offsets=np.arange(150)*.003
    for x,y,R,q,u,v in rims(im):
        y+=.41
        if (d:=hypot(x,y))<.1:continue
        def edge(s,t=0,gap=1):
            scale=1-s/d
            # A width-one window on a binary mask finds the first zero,
            # including index zero when there is no background sample.
            ray=visible(f,*uv(x*scale+y*t/d,y*scale-x*t/d-.41))
            return np.argmax(np.convolve(ray,[1.]*gap,'valid')==0)
        def width(s):
            return .002*min(edge(s,k*np.arange(50)*.002) for k in (-1,1))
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
        if (z<.03 and q>.8 and straight and .02<R<.06 and
                l<(foot:=.003*edge(offsets,0,round(.8*R/.003)))<min(4*R,d)):
            # Straight walls imply w=R*(1-z/.543) at the foot.
            z=.543*(foot-R)/(d-R)
            w=R*(1-z/.543)
        if .03<z<.32 and .01<w<.09:
            center=xy(u,v,z)
            yield *center,z,R*(1-z/.543),w,q
            # A shoulder ring or collar can survive when the mouth is
            # missed. Follow its axis up to a narrower terminal section.
            if e>max(.06,2*R):
                t=width(.04-e)
                inset=.9*t
                h=.543*(l-w+e-inset)/(d+e-inset)
                if .009<(r:=t*(1-h/.543))<.65*w and .15<h<.32:
                    yield *center,h,r,w,.65*q

def pads(im):
    # Keep rims supported by a row of similar circles. A separate silhouette
    # center recovers isolated discs whose textured rims are too weak.
    circles=[xy(u,v,.003) for x,y,r,q,u,v in rims(im) if .034<r<.046]
    for u,v,c in pieces(im,300):
        p = metric32(*c.T,.003)
        area = cv2.contourArea(p)
        if .0036<area<.0065 and area>.75*pi*cv2.minEnclosingCircle(p)[1]**2:
            point = xy(u,v,.003)
            if all(gap_xy(point,p)>.025 for p in circles):
                circles.append(point)
    # A pad can be partly hidden. Extend a row one adjacent center at a time.
    rows=[]
    def longest(options):
        return max(options,key=len,default=[])
    for x,y in sorted(circles):
        rows.append(longest(row for row in rows
                            if .069<x-row[-1][0]<.104 and abs(y-row[-1][1])<.012)+[(x,y)])
    best=longest(rows)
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
        # Evaluate the brighter retry first. The primary hole measurement
        # then remains available to the single-opening tests below.
        for index in (1,0):
            found=[]
            for c in layers[index]:
                a=cv2.contourArea(c,True)
                if a>max(3,.012*area):
                    dx,dy=local(c).mean(1)
                    if abs(dx)<.25*w and abs(dy)<.30*h:found.append((a,dy/h))
            if found:
                size,dy=max(found)
                if any(a>.66*size and abs(dy-r)>.22 for a,r in found):return 8
            if index:exposed=found
        if found:
            if np.ptp(x[y>.25*h])<.65*w and dy<.05:return 4
            if abs(dy)<.10 and size>.15*area:return 0
            if abs(dy)>.09 and ((not exposed and size>.08*area) or any(abs(dy-r)<.08 for a,r in exposed)):
                return 6 if dy<0 else 9
        if w<.55*h:return 1

        # Retry shallow notches with the brighter cut. Index sides
        # left and right by the sign of the midpoint.
        for cut in layers:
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
        if ly>0>ry and right>2.5:return 2
        return 3 if left>3 else None

    for labels,i,(u,v,w,h,n) in components(mask):
        if not 95<n<650:
            continue
        m=labels[v:v+h,u:u+w]==i
        b=im[v:v+h,u:u+w].sum(2)
        peak = np.percentile(b[m],90)
        # Remove shaded vertical walls at two brightness levels.
        layers=[outlines(m&(b>=cut*peak),True,True) for cut in (.70,.86)]
        outline=max(layers[0],key=cv2.contourArea)
        p=projected(outline,.012,[u,v])
        o,(w,h),a = cv2.minAreaRect(p)
        if w>h:w,h,a=h,w,a-90
        if not .035<h<.065 or w<.01:
            continue
        a *= pi/180
        t = np.column_stack(axes(a))
        x,y = ((p-o)@t).T
        if (d:=digit()) is None:continue
        # Pinch across a slender stem below the crossbar.
        if d in (1,7):
            p = p[y<h*.16]
            if len(p)<4:
                continue
            a = (azimuth(np.linalg.eigh(np.cov(p.T))[1][:,0])+pi/2)%pi-pi/2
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
    # Separate saturated glyphs touching a much paler pad or a shadow.
    if len(out)<len(goals):
        for candidate in stroke_candidates(im,mask&saturated):
            if all(gap_xy(candidate[1:],p[1:])>.028 for p in out):
                out.append(candidate)
    return out

def nest_box(c,empty=False):
    a=cv2.approxPolyDP(c,3,True)[:,0]
    b=np.roll(a,-1,0)
    # Visible endpoints of the front bottom edge, paired with the far rim.
    dx,dy=(b-a).T
    front=np.argmax((a[:,1]+b[:,1])/2-.3*abs(dy)+.25*abs(dx))
    back=np.argmax(-dx-.7*abs(dy))
    vertices=metric(*a.T)
    P,Q=[vertices[[i,(i+1)%len(a)]] for i in (front,back)]
    u,v=P[1]-P[0],Q[1]-Q[0]
    d=hypot(*u)
    if not .12<d<.32 or (back_length:=hypot(*v))<d:return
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
    center=o+t*mid+span_center(y[core],normal)-r*height/2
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
        bands=[(abs(v)<.22*width)&(q>.16*length)&(q<.4*length) for q in (-u,u)]
        val=[light[b].mean() for b in (bands if all(map(np.any,bands)) else ends)]
    sign=1 if val[1]>val[0] else -1
    z=max(.014,.48*height)
    pinch=.89*width
    if pinch>.060:
        points=plane_xy(p,.5*height/.543)
        relative=points-center
        along=relative@t
        weight=np.maximum(.25,1-(along/(.55*length))**2)
        cov=np.cov(points.T,aweights=weight)-np.outer(r,r)*height**2/12
        axis=np.linalg.eigh(cov)[1][:,1]
        if abs(dot:=axis@t)>.94:t=np.sign(dot)*axis
        n=perp(t)
        margin=np.clip(.25*(opening-length),0,.006)
        offset=np.clip(np.average(along,weights=weight),-margin,margin)
        band=abs(relative@t-offset)<.014
        contact=.060
        if band.sum()>=8:
            low,high=np.percentile(relative[band]@n,[3,97])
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


def package_path(path,side,src,dst,w,length,box,kind,slow):
    # Every leg starts with one pick and one reversed pick. Refine the
    # pickup first, then choose the transfer and the release for its role.
    frame=box_frame(box,src)
    x,y,t,n,A,D,h=frame
    center=box[0]
    opening=path[0][0][6]
    pickup(path,side,src,w,length,kind,slow,frame)
    (start,_),(out,ticks),drop,(opened,_),_=path[-5:]
    grip=out[6]
    # A donor first tests the actual low carry arc. Raise only the loaded
    # traverse, and only when the two raised endpoints are both reachable.
    if kind<0:
        for b,a,e,r,_,roll,_ in np.linspace(start,out,7)[1:-1]:
            span=arm_span(a,e,r)
            offset=[side*.3-span*sin(b),-.45+span*cos(b)]-center
            axis=load_axes(b-atan2(sin(roll)*sin(a-e-r),cos(roll)))[0]
            points=offset+np.array([-.5,0,.5])[:,None]*length*axis
            if np.hypot(*np.maximum(0,[abs(points@t)-A-.055,abs(points@n)-D])).min()<=.045:
                high,over=[ik(side,*p[:2],h+.16,0,grip) for p in (src,dst)]
                if high and over:
                    high[5],over[5]=start[5],out[5]
                    path[-4:-3]=[(high,12),(over,ticks),(out,12)]
                break
        return
    # Approach through the front opening. Guide a low release past the lip.
    front=center-n*(D+.10)
    yaw=out[0]-atan2(sin(out[5])*cos(tool_pitch(out)),cos(out[5]))
    def via(p,z):return ik(side,*p[:2],h+z,yaw,grip)
    if v:=via(front,.14):
        lo,hi=sorted((start[5],out[5]))
        v[5]=min(hi,max(lo,v[5]))
        path[-4:-3]=[(v,travel_time(front,src,12)),(out,travel_time(front,dst,14))]
        if grip>jaw(.035) and abs(x)>A+.09 and y>-D:
            corner=front+t*np.sign(x)*(A+.13)
            if bend:=via(corner,.145):
                bend[5]=.5*(start[5]+v[5])
                path[-5:-4]=[(bend,travel_time(corner,src,15,100)),(v,22)]
    if dst[2]<h and (lip:=via(dst,.015)) and max(abs(lip[5]-out[5]),abs(lip[5]-drop[0][5]))<pi:
        gap=min(opened[-1],(w+.024)/.108)
        path[-3:-1]=grasp_cycle(lip,drop[0],gap,11,4,7,10,3)
        path.insert(-5,drop)
    if slow or (kind<2 and path[0][0][6]<opening):
        for i,((a,_),(b,count)) in enumerate(zip(path,path[1:]),1):
            if a[6]==b[6]==grip:
                turn=abs((b[0]-b[5])-(a[0]-a[5]))
                reach=max(abs(np.subtract(b[1:4],a[1:4])))
                path[i]=b,max(count,ceil(17*turn),ceil(15*reach))


def box_frame(box,point):
    # The origin and tangent can change after each landing. Reproject
    # from the current frame for each handoff, contact and retry.
    center,t,L,depth,h=box
    n=perp(t)
    delta=point[:2]-center
    return delta@t,delta@n,t,n,L/2,depth/2,h


def pickup(path,side,src,w,length,kind,slow,frame):
    x,y,t,n,A,D,h=frame
    angle=src[3]
    (top,_),(low,_),(closed,close),(_,rise),(out,_)=path[:5]
    opening=top[6]
    grip=closed[6]
    jaw_axis=heading(angle)
    radius=.054*opening
    reach=radius*abs(n@jaw_axis)
    bow=abs(arm_span(*(low+.15*(np.array(top)-low))[1:4])-cost(side,src))
    pinch=.89*w>.060 or kind>1 or (kind>=0 and (
        (kind!=1 and (slow or bow*abs(sin(low[5]))>=(.108*opening-.014-w)/2)) or bow*abs(cos(low[5]))>=.14*length))
    # Try the outside approach first. An unreachable high detour must
    # not suppress a feasible vertical approach from the original hover.
    for outside in (True,False):
        if outside:
            if kind==1 or not A<abs(x)<A+.14 or abs(y)>D+max(.065,reach+.050):continue
            shift=t*np.sign(x)*(A+.15-abs(x))
            if y<-2*D/3:shift-=n*(D+.11+y)
            if y<-D and max(-y-D-reach,abs(x)-A-.055-radius*abs(t@jaw_axis))<.030 and src[4]>.035:
                opening=min(opening,(src[4]/.89+.026)/.108)
                shift-=n*reach
        else:
            if not pinch:break
            opening=top[6]
        for a in (angle,angle+pi):
            high=ik(side,*(src[:2]+shift),h+.125,a,opening) if outside else top
            near=ik(side,*src[:2],.053 if outside else .068,a,opening)
            if not high or not near or abs(high[5]-near[5])>=pi:continue
            diff=abs(near[5]-low[5])
            if outside:
                if diff>.5 or abs(high[5]-out[5])>=pi:continue
            elif diff>=.5:continue
            gap=top[6]-grip
            count=ceil(32*gap)
            cycle=grasp_cycle(near,low[:6]+[opening],grip,15 if opening<top[6] else 9+outside,7,
                               (close if gap<=.30 else count) if outside else max(8,count),7-outside,2*(not outside or kind==3))
            path[:4]=[(high,12)]+cycle+[(high[:6]+[grip],12 if outside else rise)]
            return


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
            # Stable score order preserves the first tie. Solve both wrists
            # only until the first reachable, collision-free staging point.
            options=[]
            if not path or cost(receiver,src)>=.495:
                donor=-receiver
                others=[item for item in items if item[0]!=src]
                obstacles=[(.28,*center)]+[(l,*p[:2]) for p,_,l in others]
                for space,point,free in supports(obstacles,L):
                    tight=free<.008
                    if tight and (space+L/2<.02 or gap_xy(point,center)<.14+L/2+.008):continue
                    for k in (0,1,-1,2):
                        options.append((tight,.025*abs(k)-space,(*point,src[2],final+k*pi/2,src[4])))
            for tight,_,stage in sorted(options,key=lambda p:p[:2]):
                if tight and not nest_room(stage,w,L,others):continue
                first=nest_path(donor,src,stage,w,.14)
                if first and (second:=nest_path(receiver,stage,dst,w,high)):
                    yield donor,first,src,stage,w,L,-1
                    yield receiver,second,stage,dst,w,L,1
                    break
            else:
                if not path:continue
                yield receiver,path,src,dst,w,L,0
            items.remove((src,w,L))

def nest_receive(im,stage,width,length,box=None):
    best=None
    def shapes():
        yield from (c for _,_,c in pieces(im,150))
        if not box or best or width>.035:return
        x,y,_,n,A,D,_=box_frame(box,stage)
        if y>-D-.035 or abs(x)>A+length:return
        mask=objects(im)
        j,i=np.where(mask)
        cut=(metric(i,j)-box[0])@n>-D-.018
        mask[j[cut],i[cut]]=0
        yield from (c for c in outlines(mask) if cv2.contourArea(c)>=150)
    for contour in shapes():
        if not (item:=nest_item(im,contour)):continue
        pose,w,span=item
        z,a,pinch=stage[2:]
        distance=gap_xy(stage,pose)
        u,v=w/width,span/length
        if distance>length/2+width or not (.6<u<1.5 and .6<v<1.4):continue
        turn=pose[3]-a
        delta=(turn+pi/2)%pi-pi/2
        if box:
            if width<.035 and .28*length<distance<.5*length and abs(v-1)<.10 and abs(u-1)<.15 and cos(turn)<-.90:delta=turn
            elif distance>.28*length or abs(delta)>.55:continue
        score = distance + abs(span-length) + 2*abs(width-w)
        if not best or score<best[0]:
            # The handoff supplies the front direction. The outline supplies
            # only a rotation modulo a half turn.
            if box:pinch=min(pinch,pose[4])
            elif min(width,w)>.055 and pose[4]<pinch-.003:
                pinch=pose[4]
                z=min(z,pose[2])
            best=score,(*pose[:2],z,a+delta,pinch),w
    if best:return best[1:]


def nest_watch(im,box):
    # Retain the dimensions and update only a credible rigid displacement.
    # The route iterator shares these two vectors with the image loop.
    center,t,length,depth,height=box
    for _,_,c in pieces(im,4000):
        if not (other:=nest_box(c)):continue
        p,v,l,d,_=other
        if abs(length-l)<.018 and abs(depth-d)<.028 and (shift:=gap_xy(p,center))<.12 and (cosine:=t@v)>.78:
            if shift>.009 or cosine<.998:center[:],t[:]=p,v
            return


def nest_contact(im,pose,w,length,box=None,offset=0,side=0):
    # Work in the same jaw frame for a handle and its crosspiece.
    axis,n=load_axes(pose[3])
    j,i=np.where(objects(im))
    delta=metric(i,j,.010 if box else .45*w)-pose[:2]
    u,v=delta@axis,delta@n
    use=((u>.31*length)&(u<.56*length)&(abs(v)<.040) if box else
         (abs(u)<length/2)&(abs(v)<.035))
    u,v=u[use],v[use]
    if len(v)<20:return
    if not box:
        # A shaft balances at the centroid weighted by section area.
        edges=np.linspace(-length/2,length/2,16)
        bins=np.digitize(u,edges)
        spans=np.array([np.ptp(b) if len(b:=v[bins==k])>3 else 0 for k in range(1,16)])
        if np.count_nonzero(spans)<12:return
        shift=np.clip(np.average((edges[:-1]+edges[1:])/2,weights=spans**2),-.18*length,.18*length)
        v=v[abs(u-shift)<.009]
        if len(v)<10 or abs(shift)<.045*length:return
    lo,hi=np.percentile(v,[1,99] if box else [3,97])
    span,across=hi-lo,(hi+lo)/2
    if box:
        if min(hi,-lo)<max(w,.017) or span>.071:return
        left,right=u[v<lo*.65],u[v>hi*.65]
        if min(len(left),len(right))<4:return
        a,b=map(np.median,(left,right))
        if abs(a-b)>.013:return
        shift=(a+b)/2
    elif not .65*w<span<1.65*w or abs(across)>.006:return
    point=pose[:2]+axis*shift+n*across
    if not box:return (*point,*pose[2:4],pose[4]-.003),shift
    x,y,t,n,A,D,h=box_frame(box,point)
    reach=.054*min(1,jaw(.89*span)+.24)
    room=D-span/2-.012
    if room<0 or shift>A-.016 or max(abs(x)-A,abs(y)-D)<reach+.010:return
    src=(*point,.014,pose[3],.89*span)
    dst=(*(box[0]-t*shift+n*np.clip(offset-across,-room,room)),h+.022,azimuth(t)-pi/2)
    if path:=nest_path(side,src,dst,span,h+.148):return path,src,dst,span


def pack(m,im):
    if not (scene:=nest_scene(im)):return
    box,items=scene
    center,t,L,depth,h=box
    high=h+.148
    m.spent=24
    missed=[]
    # Every leg carries its actual endpoints. A broad-head retry still
    # falls back to a shaft grasp if either contact or reach fails.
    def trips():
        yield from nest_routes(items,box)
        for side,src,w,length,offset in missed:
            if not (match:=nest_receive(im,src,w,length,box)):continue
            pose,width=match
            x,y,_,n,A,D,_=box_frame(box,pose)
            if abs(x)<A+.05 and abs(y)<D+.04:continue
            head=width<.035 and nest_contact(im,pose,width,length,box,offset,side)
            if head:
                path,pose,dst,width=head
            else:
                shift=.10*length if width<.035 else 0
                x,y,z,a,pinch=pose
                pose=(x+shift*sin(a),y-shift*cos(a),max(.014,z-.004),a,pinch-(.005 if shift else 0))
                gap=min(w,width)
                dst=(*(center+n*offset-t*shift),h+(.031 if .89*gap>.060 else .022),azimuth(t)-pi/2)
                path=nest_path(side,pose,dst,gap,high,width)
            if path:yield side,path,pose,dst,width,length,3 if head else 2

    for side,path,src,dst,w,length,kind in trips():
        # kind = -1 for donor, 0 for direct, 1 for receiver, 2 for a
        # shaft retry and 3 for a broad-head retry.
        slow=kind==3
        pickup=src
        match=(nest_receive(im,src,w,length) if kind==1 else
               not kind and w<.035 and nest_contact(im,src,w,length))
        if match:
            pose,shift=match
            if kind or abs(shift)>w or cos(src[3]-dst[3])<-.7:
                target=dst if kind else (*(dst[:2]-shift*t),*dst[2:])
                if adjusted:=nest_path(side,pose,target,w,high):
                    slow=not kind or w>.055 and pose[4]<src[4]-.003
                    if kind:pickup=pose
                    path,src,dst=adjusted,pose,target
        package_path(path,side,src,dst,w,length,box,kind,slow)
        offset=box_frame(box,dst)[1]
        if not (rows:=m.take(path,side,CLEAR,1300)):
            if kind>1:continue
            return
        im=yield rows
        if kind>=0:
            nest_watch(im,box)
            if kind<2 and nest_receive(im,pickup,w,length,box):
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
            delta=edge[j]-edge[j-1]
            axis=perp(delta)/hypot(*delta)
            if axis@d<0: axis=-axis
            q=metric(*c.T,.038)
            r=(lip-q)@axis
            length=r.max()
            r=length-r
            if .22<length<.34:
                shaft=q[(r>.02)&(r<.09)]
                if len(shaft)<2: continue
                cross=perp(axis)
                lateral=(shaft-lip)@cross
                grip=lip-(length-.06)*axis+span_center(lateral,cross)
                # A far handle can be grasped nearer its neck to avoid
                # tilting the wrist at first contact.
                grip+=np.clip(cost(-1,grip)-.5,0,.034)*axis
                pan=grip,azimuth(axis),lip-grip
        elif .045<h<.13:
            x=p@d
            start=x.min()
            x-=start
            shaft=p[(x>.022)&(x<.113)]@t
            if len(shaft)<2: continue
            grip=d*(start+.073)+span_center(shaft,t)
            # The working face is the far edge on the protruding side.
            q=metric(*poly.T,.015)
            score=(q-grip)@t
            if -score.min()>score.max():t,score=-t,-score
            j=(np.minimum(score,np.roll(score,1))+
               .5*abs((q-np.roll(q,1,axis=0))@d)).argmax()
            face=(q[j]+q[j-1])/2
            edge=q[j]-q[j-1]
            if edge@perp(t)>0: edge=-edge
            span=hypot(*edge)
            if .055<span<.14:
                brush=grip,azimuth(d),face-grip,azimuth(edge),span
    return pan,brush


def broom_turn(p,a):
    return np.array(axes(a)).T.copy()@p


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
    best=np.inf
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
        gaps=np.diff(y[order]).argsort()[::-1]+1
        for count in range(1,min(3,len(x))+1):
            cuts=np.sort(gaps[:count-1])
            strokes=[]
            score=.035*abs(a)+.013*count+max(0,np.ptp(y)-.13)
            for group in np.split(order,cuts):
                lane=y[group]
                center=span_center(lane)
                start=(x[group].max()+.063)*d+center*t-offset
                end=lip+np.clip(center-mid,-.02,.02)*t-offset
                width=np.ptp(lane)
                score+=max(0,width-.056)+.1*width
                strokes.append((start,end,x[group].min()-lip@d))
            if score>=best or any(not .12<cost(1,g)<.45 or g[1]<-.34
                                  for pair in strokes for g in pair[:2]): continue
            best=score
            result=lip,a,strokes,brush[1]+turn
    # When the blocks are far from the left base, bring the mouth closer
    # to the arm and lengthen the brush stroke instead.
    if result or setback>=.16:return result
    return scoop_lane(pan,brush,blocks,setback+.08)


def gather_lip(im,lip,d,bearing=False):
    # Scan from inside the tray toward the table, ignoring the two corners.
    # A block touching the edge only contaminates some of the scan lines.
    x=np.arange(-.052,.055,.002)
    y=np.linspace(-.062,.062,25)
    seen=strip_samples(objects(im),lip,d,x,y,0,False)
    stop=np.argmax(~seen,axis=0)
    edge=x[stop[stop>4]]
    if len(edge)<12: return
    shift=float(np.median(edge))
    if bearing:return shift,atan2(-np.polyfit(y[stop>4],edge,1)[0],1)
    return shift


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
    # Empty rows span the whole strip and fail the width gate.
    low=y[mask.argmax(1)]
    high=y[::-1][mask[:,::-1].argmax(1)]
    width=high-low
    good=(width>.024)&(width<.044)
    return x[good],(high[good]+low[good])/2,width[good]


def lip_shaft(im,pan,retry=False):
    p,a,off=pan
    axis,cross=axes(a)
    lip=p+off
    far=cost(-1,p)>.46
    z=.029 if retry or far else .033
    g=.76 if far else .72
    x,y,width=dust_shaft(im,pan)
    if len(x)>=20:
        w,b=np.polyfit(x,y,1)
        along=np.clip(-off@axis+retry*.013,-.241,-.192)
        mid=b+w*along
        err=abs(mid+off@cross)
        # Keep the margin subtraction order at the centering threshold.
        if abs(w)<=.10 and err<=.016 and (far or retry or abs(w)>=.03 or .054*.62-.010-np.median(width)/2-err<=.002):
            grip=lip+along*axis+mid*cross
            return grip,a+atan2(w,1),lip-grip,z,g
    return (*pan,z,g) if retry or far else (*pan,.034,.62)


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
    hold=base+(shift+slide)*d
    head=reach_at(brush,yaw)
    reach=brush[2]@heading(brush[1])
    left,right=[],[]
    if target:
        edge,far,center=target
        advance=next(x for x in (.037,.022,0) if not x or cost(-1,hold+x*d)<.458)
        begin=edge+(far+.061)*d+center*t-head
        stop=edge+(advance-min(.108,.118+(edge-lip)@d-slide))*d+np.clip(center*.55,-.037,.037)*t-head
        strokes=[(begin,stop,advance)]
        n=58 if far>.14 else 42
    else:
        left=scoop_pick(pan,*pan[3:],.068 if cost(-1,pan[0])>.46 else .108)
        right=scoop_pick(brush,.016)
        n=71
    def tray(distance):return held(hold+distance*d,z,a,1,pitch)
    last=0
    for i,(start,stop,advance) in enumerate(strokes):
        if not target:
            advance=min([.064]+[dist-.026 for _,_,dist in strokes[i+1:]])
            stop=stop+(advance+correction-.097)*d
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
            left.append(tray(last+(advance-last)*load))
        right+=[held(stop,right[-1][1],bearing,6,.24),held(stop,.108,bearing,14 if target else 19)]
        left+=[tray(advance)]*2
        last=advance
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
    if not edge and not settle:
        expected=expected-.064*d
        edge=gather_lip(im,expected,d,True)
    if not edge:return
    shift,turn=edge
    lip=expected+shift*d
    # A skewed rim puts the corners at different depths. Measure cube
    # penetration perpendicular to the visible edge after the last pass.
    if settle and .2<abs(turn)<.55: d=broom_turn(d,turn)
    t=perp(d)
    # A side swipe can send a cube beyond the near-lip scan. Filter
    # for isolated square silhouettes to reject the raised brush.
    if wide:
        far=[(x,y) for p in finish_blocks(im) if .13<(x:=(p-lip)@d)<.32 and abs(y:=(p-lip)@t)<.18]
        if far:
            depth,lateral=max(far)
            return lip,depth+.015,lateral
    # The release check includes cubes barely inside the tray. Exclude
    # the resting brush and its bright bristles from this shorter strip.
    x=np.arange(*((-.060,.044) if settle else (-.036,.132)),.0025)
    y=np.arange(-.092,.093,.0025)
    rgb=strip_samples(im,lip,d,x,y,.012)
    h,s,v=hsv(rgb)
    mask=(v>120)&((h<4)|(h>34)|((h>15)&(s>165))|((v>205)&(s<36)))
    seen=[]
    ends=[]
    for _,i,j in regions(mask,26,730):
        u,v=x[i],y[j]
        if u.mean()>(-.033 if settle else -.018):
            seen.append((u.max(),v.min(),v.max()))
            if (u>0).mean()>.25:ends.append((span_center(v),u.max()))
    if seen:
        reach,lo,hi=np.array(seen).T
        # Scan the two exposed ends in order, ignoring mostly seated groups.
        if span and reach.max()<.04 and ends and max(ends)[0]-min(ends)[0]>span:
            c,r=(max if second else min)(ends)
            return lip,r,c
        return lip,reach.max(),(lo.min()+hi.max())/2


def dust_check(im,source,lip,d,normal):
    # Return a destination shift, a retry displacement or neither.
    # Verify the orientation too. A stationary oblique lip crossing
    # the desired opening can have a deceptively small median error.
    origin=source[0]+source[2]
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
    elif gap_xy(lip,origin)>.09:
        center=dust_shaft(im,source)[1]
        if len(center)>=30 and abs(np.median(center))<.02: return None,0.
    return None,old if old is not None and abs(old)<=.018 else None


def sweep(m,im):
    pan,brush=sweep_tools(im)
    blocks=finish_blocks(im)
    if not (pan and brush and len(blocks) and scoop_handoff(m,pan,scoop_brush(brush))):return
    # The allowance here excludes the initial arm clearing motion.
    m.spent=0
    im=yield m.park()
    for attempt in range(4):
        pan,brush=sweep_tools(im)
        if pan and brush and cost(1,brush[0])<.45 and .11<hypot(*brush[2])<.19: break
        if attempt==3: return
        im=yield m.take([(m.q,10)])
    fresh=finish_blocks(im)
    span=brush[4]
    brush=scoop_brush(brush)
    source=pan
    survey=im
    pan=lip_shaft(survey,source)
    route=scoop_lane(pan,brush,fresh if len(fresh)==len(blocks) else blocks)
    if not route:return
    left,right,slide=scoop_plan(pan,brush,route)
    if not (left and right):return
    im=yield m.take(together(left,right)[:6])
    lip,a=route[:2]
    d=heading(a)
    normal=heading(source[1])
    for attempt in range(2):
        correction,old=dust_check(im,source,lip,d,normal)
        if correction is not None: break
        # Keep the right hand holding the brush in its ready position.
        # Lift the empty left hand and regrasp lower and nearer the neck.
        if not attempt:
            if old is None:
                correction=0
                break
            retry=lip_shaft(survey,source,True)
            retry=(retry[0]+old*normal,*retry[1:])
            if again:=scoop_plan(retry,brush,route)[0]:
                if rows:=m.take([(left[4][0],13)]+again[:6],-1,None,950,together(again,right)[6:]):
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
        if all(path and abs(path[5][0][5]-q[5])<.01
                                  for path,q in zip(corrected,m.q)):
            left,right=corrected
    im=yield m.take(together(left,right)[6:-3])
    expected=lip+(slide+correction)*d
    # Spend at most one correction on a distant cube, leaving the
    # second for the lip even if the outlier has not moved. Allow
    # 141 rows for the diagonal pass, 42 for release, 14 to park clear.
    for attempt in range(2):
        for width in (span,None):
            if not (target:=finish_band(im,expected,d,False,width and not attempt and m.spent<=753,width,attempt)):break
            lpath,rpath,advance=scoop_plan(pan,brush,route,0,target,slide)
            if lpath and rpath:break
        else:break
        # Retain both wrist branches through release.
        if not target or not aligned(lpath,m.q[0]) or not aligned(rpath,m.q[1]):break
        steps=together(lpath,rpath)
        if not (rows:=m.take(steps[:-3],0,None,950,steps[-3:])):break
        left,right=lpath,rpath
        slide+=advance
        expected=target[0]+advance*d
        im=yield rows
    near=finish_band(im,expected,d,True)
    if near and -.024<near[1]<.026:
        advance=near[1]+.024
        _,base,pitch,_,height=pan_frame(pan,route)
        p=base+(slide+advance)*d
        path=scoop_path(-1,[held(p,height,a,18,pitch)]+put_down(p,pan[3],a,12))
        if aligned(path,m.q[0]):
            steps=together(path,[right[-3],(right[-3][0],12),*right[-2:]])
            if rows:=m.take(steps,0,None,950):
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

def bread_pickup(im,base,x,y,second,relay):
    # Each candidate shares the rack bearing. Require all three open-pad
    # strips to remain in view before replacing the nominal donor.
    rail=np.linspace(-.042,.042,41)
    def gold(lines,strict=False):
        u,v=np.floor(uv(*np.moveaxis(lines,-1,0),.102)).astype(int)
        if u.min()<0 or v.min()<0 or u.max()>=640 or v.max()>=480:return np.zeros_like(u)
        return crust_mask(im[v,u],*((230,205,43) if strict else (221,190,40)))
    if relay:
        # Use the wider approach only for an isolated, upright donor.
        span=np.arange(.041,.097,.001)
        wide=gold(grid_xy(base,x,span,np.linspace(-.043,.045,45)),True)
        score=np.minimum(wide[:,:22].mean(1),wide[:,22:].mean(1))
        outer=span>=.068
        peak=score[outer].max()
        if peak>.75 and peak>score[~outer].max()+.15:
            return base+span[outer&(score>=.85*peak)].mean()*x,.46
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
        return p,.36
    return None,None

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
            if origin and origin[0] is not None:
                p,t,h=origin[0]
                b,r,w=v
                for f in ease(np.arange(1,n+1)/n):
                    lift=1-(1-f)**3 if len(origin)>1 and origin[1] else f
                    yield pose(s,(p+f*(b-p),t+f*(r-t),h+lift*(w-h)),g),1,s
            elif v is None:yield CLEAR[0],n,s
            else:
                q=pose(s,v,g)
                if q or origin:yield q,n,s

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
    if not (pickup:=joint_path(steps(first))):return
    over=dst,a,z+.106
    second.append((1,over,.09,150 if direct else 100,top,direct))
    if not (carry:=joint_path(steps(second))):return
    def lower(adjust):
        aim=dst+adjust*y
        aligned=aim,a,z+.106
        insert=aim,a,z+.020
        slide=[(1,aligned,.09,24 if adjust>.014 else 18,over)] if adjust else []
        return joint_path(steps(slide+[(1,insert,.09,43,aligned),(1,insert,.09,6),
                                     (1,insert,.41,15),(1,aligned,.41,22,insert)]))
    if lower(0):return pickup,carry,lower

def toast_shift(im):
    # In the side-on handoff view, back-project the visible crust endpoints
    # onto the front face. Its horizontal error becomes longitudinal at drop.
    crop=im[250:310,250:390]
    # The donor shadows one end. Recover the dim crust by chroma
    # if no bright contour spans the width of a whole slice.
    for color in ((206,160,22),(156,118,27,14)):
        for c in outlines(crust_mask(crop,*color)):
            if cv2.contourArea(c)<320:continue
            x,y=xy(*(c[:,0].T+250.5))
            line=x*.15/(y+.41)
            if .085<np.ptp(line)<.125:
                return np.clip(span_center(line),-.018,.018)
    return 0

def mug_ends(i,j,z):
    tips=[]
    for d in (-i,i):
        near=d>=d.max()-1
        tips.append(xy(i[near].mean(),j[near].mean(),z))
    return np.array(tips)


def mug_rack(im,lab,h,s,v):
    green=im[:,:,1]
    for mask in (morph((h>13)&(h<34)&(s>31)&(v>100),1,True),
                 morph((green>120)&(cv2.subtract(green,im[:,:,2])>20)),lab):
        for labels,k,(_,top,w,height,_) in components(mask):
            if height<120 or w<80:continue
            component=labels==k
            j,i=np.where(component)
            upper=j<top+65
            high=mug_ends(i[upper],j[upper],.347)
            x,y=high.mean(0)
            use=(j>uv(x,y,.25)[1])&(j<uv(x,y,.10)[1])
            if use.sum()<30:continue
            low=mug_ends(i[use],j[use],.183)
            if np.linalg.norm(low-high,None,1).max()>.012:continue
            x,y=low.mean(0)
            delta=(low[1]-low[0])/2
            length=hypot(*delta)
            if .075<length<.10 and visible(component|lab,*uv(x,y,np.linspace(.13,.32,15))).mean()>=.8:
                yaw=azimuth(delta)
                return [(np.array([x,y,h]),length,*basis(t)) for h,t in ((.183,yaw+pi),(.183,yaw),(.183+.082,yaw-pi/2))]

def mug_handles(im,lab,hue,sat,value):
    """Fit an upright wall to each silhouette and locate its projecting handle."""
    # Keep dark ceramics, thin handles and saturated edges omitted by the
    # shared mask. Reject isolated pixels and components touching the border.
    mask=lab|(value<65)|((value<100)&(hue>11))|(hue>14)|((hue<3)&(sat>100))
    circles=rims(im)
    mugs=list(mug_contours(mask,circles))
    # Dark edges can join a mug to the arm. Only fill vacant pegs, using
    # an independent rim vote and a separated silhouette for every addition.
    if len(mugs)>=3:return mugs
    for clean in ((value<65)|(cv2.cvtColor(im,cv2.COLOR_RGB2GRAY)>165),
                  lab&((value>=80)|(sat>=80)),((hue>14)|(hue<4))&(sat>64)):
        for mug in mug_contours(clean,circles,True):
            if all(gap_xy(mug,m)>m[3]+mug[3] for m in mugs):
                mugs.append(mug)
                if len(mugs)==3:return mugs
    return mugs


def mug_contours(mask,circles,require_rim=False):
    for contour,a,b,w,h in boxes(morph(mask),False,True):
        if not (0<a<a+w<640 and 0<b<b+h<480 and 22<w<120 and 22<h<100):
            continue
        X,Y=xy(*contour[:,0].T)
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
        dx,dy=X-x,Y-y
        rectified=np.column_stack((dx*s-dy*c,-dy*s-dx*c))
        poly,patch,dist=opening_map(rectified,500,80)
        if not require_rim:
            j,i=divmod(np.argmax(dist-np.arange(160)[:,None]*.08),160)
            t,p=(i-80)*.002,(80-j)*.002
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
                height+=np.clip(.543*(1-(near+width)/d)-height,0,.009)
            scale=1-height/.543
            radial=d*scale
            r*=scale
            if not .022<r<.065:continue
            # At each contour point measure the distance outside a cylinder.
            extra=np.minimum.reduce([np.hypot(t*z,along*z-radial) for z in
                                     np.linspace(scale,1,10)])-r
            if np.median(abs(extra))>.009:continue
            # Opening with a disk removes thin handles while preserving
            # a rounded body, including bulging walls outside the rim.
            disk=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*round(390*r)+1,)*2)
            body=cv2.morphologyEx(patch,cv2.MORPH_OPEN,disk)
            projected=cv2.distanceTransform(1-body,cv2.DIST_L2,5)
            protrusion=projected[tuple(poly.clip(0,159).T[::-1])]*.002
            salience=np.minimum(extra,.4*extra+protrusion)
            arc=np.median([np.roll(salience,k) for k in range(-2,3)],0)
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
                angle-=atan2(side*factor,(front+d)*factor-radial)
            # A flared wall lets a vertical pinch rock between the ends
            # of the pads. Confirm a narrow foot from both its distance
            # to the rim centre and the width of its lower silhouette.
            change=r-(radial-near)
            taper=min(.25,atan2(change,height)) if r>.04 and width<.75*r and .009<change<.4*height else 0.
            yield x*scale,y*scale-.41,height,r,angle,taper
            break

up=np.array([0.,0.,1.])

def rotate_axes(a,u,v):
    c,s=cos(a),sin(a)
    return c*u-s*v,c*v+s*u

def grasp_cycle(high,low,g=.14,approach=20,descent=12,close=10,rise=26,settle=0):
    # Approach, descend, change finger width, settle in contact and back out.
    fixed=low[:6]+[g]
    return [(high,approach),(low,descent),(fixed,close)]+[(fixed,settle)]*bool(settle)+[(high[:6]+[g],rise)]

def peg_distance(p,peg):
    # Preserve both scalar products and addition order for tied costs.
    o,_,d,_=peg
    return (p[0]-o[0])*d[0]+(p[1]-o[1])*d[1]

def mug_assign(pegs,mugs):
    # A grasp and its inspection views depend on the mug and wrist only.
    # Retain one best sign per turn before comparing full assignments.
    options=[[],[],[]]
    for mug,s in sites(mugs,(-1,1)):
        x,y,h,r,a,_=mug
        X,Y=x-r*cos(a),y-r*sin(a)
        reach=cost(s,(X,Y))
        gap=.52 if r>.04 else .45
        trials=[[],[],[],[]]
        pivot=mug_pair(h,r,[])
        for sign,yaw in ((1,a),(-1,a+pi)):
            low,high=[ik(s,X,Y,z,yaw,gap) for z in (h-.012,h+.085)]
            if (not low or not high or abs(high[5]-low[5])>pi or (tilt:=tool_pitch(low))>.28
                    or not (view:=mug_views(s,mug,high[5],sign))):continue
            spin,views=view
            q,p,f,tool,_=views[-1]
            centre=p+r*f+(.5*h-.012)*tool
            # Every peg has the same XY pole. Test the initial reach once.
            crossing=cost(s,pegs[0][0])<reach and gap_xy((X,Y),pegs[0][0])<UPPER
            for choices,k,turn in zip(trials,(0,1,2,2),(-1,1,1,-1)):
                peg=pegs[k]
                if not (result:=mug_thread(s,peg,turn,sign,q[5],pivot)):continue
                score,delivery=result
                score+=8*max(0,-peg_distance(centre,peg)-.5*peg[1])
                if crossing:score+=1
                score+=4*tilt+reach+.15*spin
                plan=peg[0][2],peg_distance(mug,peg),s,mug,peg,turn,sign,high,low,views,delivery,centre
                choices.append((score,plan))
        for k,choices in enumerate(trials):
            if choices:options[min(k,2)].append(ranked(choices))

    def assign(i,used):
        if i==3:return 0,[]
        best=assign(i+1,used)
        for score,plan in options[i]:
            if (mug:=plan[3]) in used:continue
            rest,tail=assign(i+1,used|{mug})
            if (value:=score-10+rest)<best[0]:best=value,[plan]+tail
        return best
    # Cross the rack before placing the nearer mug. Front tier goes last.
    return sorted(assign(0,set())[1],key=lambda p:p[:2])

def hang(m,im):
    scene=im,objects(im),*hsv(im)
    pegs=mug_rack(*scene)
    if not pegs:return
    plans=mug_assign(pegs,mug_handles(*scene))
    # Reserve time for remaining pegs and both parks, keeping path endpoints.
    def pace(path,tail=0):
        limit=remaining-reserve-tail
        n=len(path)
        if n<=limit:return path
        ticks=np.linspace(0,n-1,limit)
        return np.array([np.interp(ticks,np.arange(n),q) for q in zip(*path)]).T.tolist()

    occupied=[]
    # Reserve 15 extra steps per tapered wall, including a pause before
    # opening. Three transfers still fit in 800 steps with both parks.
    remaining=726+15*sum(p[3][5]>0 for p in plans)
    for i,(_,_,side,mug,peg,turn,sign,high,low,views,delivery,centre) in enumerate(plans):
        reserve=220*(len(plans)-i-1)
        pole,length,axis,_=peg
        h,r,a,b=mug[2:]
        if b:
            along=basis(a)[0]
            jaw,t=rotate_axes(b,along,-up)
            p=mug[:3]-r*along+.012*t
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
            frame=np.array([f,t,np.cross(f,t)])
            images.append((seen,p,frame,frame@([0.,-.41,.543]-p)))
            if line:=mug_sight(images[-1],h,r):rays.append(line)
        pivot=mug_pair(h,r,rays)
        if not pivot[2] or min(p[0] for p,*_ in rays)<1.5*r:
            # Marks near the pinch or inconsistent across the pair can
            # imitate a hole. Require support in both views to replace it.
            extra=[mug_sight(image,h,r,im) for image in images]
            if (all(extra) and sum(ray[2] for ray in extra)>3
                    and (correction:=mug_pair(h,r,extra,True))
                    and np.linalg.norm(np.subtract(correction,pivot))>.008):
                pivot=correction
        if pivot[2]:
            pivot=mug_clearance(pivot,im,*images[-1])
        approach=mug_thread(side,peg,turn,sign,m.q[(side+1)//2,5],pivot,occupied,pegs[2])
        for j,(q,n) in enumerate(approach[1] if approach else delivery):
            if b:
                if j==3:m(m.q,2)
                n+=(8,3,2,0,0)[j]
            m(q,n,side)
            if not j:
                # The lift peaks midway from inspection to the peg.
                # Check a horizontal clearance disk there, and taper
                # shoulder and wrist equally to preserve tool pitch.
                middle=(centre+pole+length*axis)/2
                if any(gap_xy(middle,p[3])<r+p[3][3]+.012 for p in plans[i+1:]):
                    for k,row in enumerate(m.moves[:-1],1):
                        row[(side+1)//2,[1,3]]-=.16*sin(pi*k/len(m.moves))**2
        path=pace(m.park())
        remaining-=len(path)
        clear=yield path
        if (sample:=change_window(im,clear,pole+(length-.018)*axis-.01*up,27)) and (sample[0]>32).mean()>.14:
            occupied.append(pole+.7*length*axis-.05*up)

def change_window(empty,seen,point,width):
    # A square centred on the projected point, only if wholly in frame.
    x,y=(round(u)-width//2 for u in uv(*point))
    if 0<=x<=640-width and 0<=y<=480-width:
        crop=np.s_[y:y+width,x:x+width]
        return cv2.absdiff(empty[crop],seen[crop]).max(2),x,y

def wrist_spin(wrist,path):
    return max(abs(np.diff([wrist]+wrists(path))))

def mug_views(s,mug,wrist,sign):
    # Present the grip at two elevations relative to the camera. The
    # second view faces the camera more directly and reduces parallax.
    p=np.array([s*np.clip(s*mug[0],.17,.34),-.215,.172])
    away=unit(np.r_[p[:2]+RAY,0])
    axis=np.array([away[1],-away[0],0])
    options=[]
    for f in (axis,-axis):
        views=[]
        for tilt,n in ((.12,29),(.74,16)):
            t=-sin(tilt)*away-[0,0,cos(tilt)]
            q=orient(s,p,t,sign*f,.14)
            if not q:break
            u,v=uv(*(p+(2*mug[3]+.01)*f+.02*t))
            if not (26<u<614 and 26<v<454):break
            views.append((q,p,f,t,n))
        else:
            if (spin:=wrist_spin(wrist,views))<pi:options.append((spin,views))
    return ranked(options)

def mug_pair(h,r,rays,recovered=False):
    # A single oblique image cannot resolve depth. In two views solve
    # the lateral offset by intersecting the rays in jaw coordinates.
    default=np.array([2*r+.002,.45*h-.004] if h<1.8*r else [2*r+.016,.45*h-.012])
    if not rays:return *default,0.
    p,k=rays[-1][:2]
    if len(rays)>1:
        q,l=rays[0][:2]
        diff=k-l
        if (norm:=diff@diff)>.06:
            d=(q-p)@diff/norm
            # The opening of a short, flared mug can even sit above the
            # grip. Allow a larger correction for a corroborated silhouette.
            depth,gap,limit=(.037,.01,.05) if recovered else (.026,.008,.032)
            # A foreshortened loop shifts the apparent centre in one
            # view. If the closest point is too deep, try the shallowest
            # depth consistent with both rays before losing the estimate.
            residual=p-q+d*diff
            if abs(d)>depth and (slack:=gap*gap-residual@residual)>0:
                d-=np.sign(d)*min(abs(d),sqrt(slack/norm))
            centre=(p+q+d*(k+l))/2
            if (abs(d)<=depth and np.linalg.norm(p-q+d*diff)<=gap+1e-12 and
                    np.linalg.norm(centre-default)<limit):
                return (*centre,d)
    if not recovered:return *(default if np.linalg.norm(k)>.8 else default+np.clip(p-default,-.02,.02)),0.

def mug_thread(s,peg,turn,sign,wrist,pivot,occupied=(),front=None):
    # Keep the measured hole on the same rising line throughout entry.
    pole,L,radial,tangent=peg
    across,down,depth=pivot
    tangent=tangent*turn
    tip=pole+L*radial
    drive=radial+[0,0,.39]
    # Approximate the swivel of the handle about the centre of the cup.
    delta=atan2(depth,.6*across)
    options=[]
    for elevation,bank in sites((.32,.16,0,-.16,-.32,-.48,-.64),
                                (0,.16,.32,.48,.64,.8,.96,1.08,1.2,-.16,-.32)):
        # Rotate about the peg to clear the rack and improve reach.
        f,t=rotate_axes(bank,tangent,sin(elevation)*radial-[0,0,cos(elevation)])
        f=rotate_axes(delta,f,np.cross(f,t))[0]
        grip=tip-across*f-down*t-depth*np.cross(f,t)
        lead,entry,target=[grip+d*drive for d in (.047,0,-.03)]
        path=joint_path((orient(s,p,t,sign*f,g),n) for p,g,n in (
            (lead,.14,38),(entry,.14,15),(target,.14,12),(target-.05*t,.45,12)))
        if not path or (spin:=wrist_spin(wrist,path))>pi:continue
        cost=(elevation-.35)**2+.4*bank*bank+.12*spin
        if front and pole[2]<front[0][2]:
            offset=target-(front[0]+front[1]*front[2])
            cost+=50*max(0,.022-np.linalg.norm(offset-np.clip(offset@t,.055,.174)*t))
        centre=target+.5*across*f+.02*t
        for obstacle in occupied:
            cost+=15*max(0,.115-np.linalg.norm(centre-obstacle))
        path.insert(-1,(path[-2][0][:6]+[.45],8))
        options.append((cost,path))
    return ranked(options)

def hand_rays(frame,u,v):
    # Intersect camera rays with z=0, then rotate into the hand frame.
    x,y=xy(u,v)
    return frame@np.array([x,y+.41,0*x-.543])

def mug_sight(image,h,r,empty=None):
    # In the gripper frame each observed hole defines a ray.
    im,_,frame,origin=image
    guess=np.array([2*r+.012,.45*h-.010])
    proposals=[]
    _,s,v=hsv(im)
    masks=[objects(im),cv2.Canny(cv2.GaussianBlur(im,(3,3),.7),35,100),cv2.Canny(im,55,110),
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
            d=hand_rays(frame,x+(w-1)*.5,y+(H-1)*.5)
            if abs(d[2])<.12:continue
            slope=d[:2]/d[2]
            pivot=origin[:2]-slope*origin[2]
            dx,dy=pivot-guess
            if -.042<dx<.024 and low<dy<.043:
                proposals.append((pivot,slope,area))
    def score(line):
        p,_,a=line
        return sum(np.linalg.norm(q-p)<.005 for q,*_ in proposals)+.025*min(a,area_cap)-np.linalg.norm(p-guess)*penalty
    if proposals:
        best=max(proposals,key=score)
        if (value:=score(best))>-.5:return *best[:2],value

def mug_clearance(pivot,empty,seen,p,frame,origin):
    # A narrow, tapered opening may have its bounding-box centre almost
    # on the inner wall. Rectify the second view onto the measured plane
    # and seek space for the peg, keeping the two-view estimate if clear.
    if not (sample:=change_window(empty,seen,p+frame.T@pivot,72)):return pivot
    diff,x,y=sample
    for contour in outlines(diff>20,True):
        if cv2.contourArea(contour,True)<=0 or cv2.pointPolygonTest(contour,(36,36),False)<0:
            continue
        u,v=contour[:,0].T
        rays=hand_rays(frame,u+x,v+y)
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

def desktop_transfer(m,im):
    # The pole identifies the stand. Rectify its foot to find the crown.
    base=None
    for c,x,y,w,h in boxes(im.max(2)<65,False,True):
        if x>50 and y+h<225 and 28<w<90 and 42<h<110 and .09<cv2.contourArea(c)/(w*h)<.34:
            bottom=c[:,0]
            base=metric(*bottom[bottom[:,1]>y+h-6].mean(0),.021)+[0,-.028]
    arch=band_top(im)
    if base is None or arch is None:return
    yaw=0
    for center,w,h,a in panels(np.all(im>[184,110,78],2),800,.021):
        if hypot(*(center-base))<=.065 and .14<w<.205 and .065<h<.12 and abs(a)<pi/4:
            base,yaw=center+.026*axes(a)[1],a
            break
    handoff=False
    if cost(-1,arch)>.462:
        mid=np.array([-.106,-.166])
        straight=np.array([0,1])
        # Tilt the right wrist away from the keyboard on approach.
        for point,z,pitch,grip,n in (
            (arch,.115,.29,.45,22),(arch,.024,.29,.45,11),
            (arch,.024,.29,.13,8),(arch-[0,.033],.098,.18,.13,15),
            (mid,.098,0,.13,23),(mid,.025,0,.13,9),
            (mid,.025,0,.45,7),(mid,.098,0,.45,8)):
            q=hand(1,point,z,straight,grip,pitch,True) if pitch else ik(1,*point,z,pi/2,grip)
            m(q,n,1)
        # Stage the left arm while withdrawing the right.
        ready=hand(-1,mid,.10,straight,.67,0,True)
        partial=(.55*CLEAR[0]+.45*np.array(ready),CLEAR[1])
        if moves:=m.take((),0,partial):
            im=yield moves
            arch=band_top(im)
            if arch is None or cost(-1,arch)>.465:return (yield m.park())
            handoff=True
    # The band starts flat. Pitch through a quarter turn to hang it vertically.
    def at(point,z,angle,grip,n,turn=0):
        m(hand(-1,point,z,axes(turn)[1],grip,angle,True),n,-1)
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

def band_top(im):
    arch=None
    for _,v,c in pieces(im,900):
        x,y,w,h=cv2.boundingRect(c)
        if .56<w/h<1.55 and 63<=w<134 and v>218 and y+h>242:
            # A rail touching the outer cup can create the highest peak.
            for band in (c,c[c[:,0]<x+.65*w]):
                y=band[:,1].min()
                top=band[band[:,1]<y+8,0]
                far=top.mean()
                if far<=x+.75*w:break
            if np.ptp(top)<8:continue
            edge=np.where(objects(im)[y:y+30,round(far)])[0]
            if len(edge):arch=metric(far,y+edge.mean(),.035)
    return arch

def desktop_scene(im,screen=None,dock=None):
    # Refit a visible deck after clearing the band. Use the initial dock
    # whenever possible, as the moving arm may hide one rail.
    white=(im.min(2)>126)&(np.ptp(im,2)<68)
    white[:147]=False
    for c,x,y,w,h in boxes(white):
        if cv2.contourArea(c)>1280 and 65<w<120 and 143<y<205 and 235<x<405:
            center,a,b,angle=long_side(projected(c,.061,0))
            if .152<a<.225 and b>=.094 and abs(angle)<=pi/4:
                screen=np.array(center),axes(angle)[1],a,b

    if not dock:
        # The slotted stand has a pair of long parallel rails and a short foot.
        cands=[]
        for c,x,y,w,h in boxes(morph(cv2.Canny(im,155,310),2)):
            if not (37<=h<=95 and w<=89 and 370<x<555 and 135<y<294):continue
            _,a,b,angle=long_side(projected(c,.04,0),90)
            if not .08<a<.175 or b<.021:continue
            t=heading(angle)
            if t[1]<0:t=-t
            # Only the near and left edges are on the thin metal foot.
            # Raised rails bias the opposite edges outwards by parallax.
            across=perp(t)
            r=-across
            foot=metric(*(c[:,0].T+.5),.003)
            slot=(min(foot@r)+.027)*r+(min(foot@t)+.068)*t
            cands.append((abs(a-.128)+abs(b-.06),slot+.008*t-.004*across,across))
        if cands:dock=ranked(cands)[1:]
    return screen,dock

def store_gear(m,im):
    screen,dock=desktop_scene(im)
    cleared=yield from desktop_transfer(m,im)
    if cleared is not None:
        screen,dock=desktop_scene(cleared,screen,dock)
    if not screen or not dock:return
    center,f,width,depth=screen
    hinge=center+.5*depth*f
    palm=.105
    # Press the lid from beyond the hinge. Stage at the first point of the arc.
    m(ik(1,*(hinge+.065*f),.233,0,.13),23,1)
    for i,a in enumerate(np.linspace(-.55,pi/2,32)):
        tilt=sin(a)
        point=hinge-palm*tilt*f+.014*f
        height=.081+palm*cos(a)+.042*max(0,-tilt)
        q=ik(1,*point,height,0,.13)
        if not i:m(q,8,1)
        m(q,2,1)
    point=hinge-palm*f+.014*f-.032*f
    for z,g in ((.088,.13),(.169,.32)):
        q=ik(1,*point,z,0,g)
        if q:m(q,14,1)
    # If the arc failed, retain the initial image exactly as on approach.
    if rows:=m.park():im=yield rows

    # Fit the shut lid against the open deck and grasp the front edge.
    white=(im.min(2)>155)&(np.ptp(im,2)<60)
    for o,w,h,a in panels(white,1850,.082,True):
        if .8*width<w<1.15*width and .109<h<.17 and hypot(*(o-center))<.11:
            center,f,depth=np.array(o),axes(a)[1],h
            break
    else:return
    lip=depth/2-.009
    front=center-lip*f
    slot,across=dock
    left=np.array([-1.,0])
    pivot=np.array([-.017,-.211])
    receive=pivot-lip*left
    offer=pivot+lip*left

    # Turn the offered computer in the horizontal plane. Keep the receiving
    # hand back until the left wrist has cleared its approach.
    wait=hand(1,receive-.032*left,.166,left,.58)
    q=CLEAR[1]
    approach=front-.05*f
    start=hand(-1,approach,.13,f,.49)
    withdraw=hand(-1,offer+.025*left,.166,-left,.56)
    if not (wait and start and withdraw) or abs(start[3])>2:return
    m((start,q),19)
    m((hand(-1,approach,.074,f,.49),q),9)
    m((hand(-1,front,.074,f,.49),q),14)
    m((hand(-1,front,.074,f,.13),q),10)
    for t in ramp(21,.092):
        m((hand(-1,front,.074+t,f,.13),q),1)
    for t in np.linspace(0,1,48)[1:]:
        a=ease(t)
        d=unit((1-a)*f-a*left)
        p=(front+lip*f)*(1-a)+pivot*a-lip*d
        m((hand(-1,p,.166,d,.13),q+ease(max(0,2*t-1))*(wait-q)),1)
    l=hand(-1,offer,.166,-left,.13)
    m((l,hand(1,receive,.166,left,.57)),12)
    q=hand(1,receive,.166,left,.125)
    m((l,q),9)
    m((hand(-1,offer,.166,-left,.56),q),7)
    m((withdraw,q),8)
    # Gripping the hinge allows the opposite edge to enter the slot first.
    for a in ramp(54):
        d=unit((1-a*a)*left+a*a*across)
        angle=a*pi/2
        p=receive*(1-a)+slot*a-a*.047*cos(angle)*d-[0,.023*sin(pi*a)]
        m((withdraw+a*(CLEAR[0]-withdraw),
           hand(1,p,.166+.027*a+.024*sin(a*pi),d,.125,angle)),1)
    # Let the leading edge stop swinging above the rails before insertion.
    def lower(z,g,n):
        m((CLEAR[0],hand(1,slot,z,across,g,pi/2)),n)
    lower(.193,.125,6)
    z=depth-.005
    for t in ramp(21,z-.193):
        lower(.193+t,.125,1)
    lower(z,.52,9)
    lower(.194,.52,8)
    yield m.take()

def toast(m,im):
    rim=toast_rim(im)
    if not rim:return

    # The repeating crust edges give the common bearing and first rail.
    gold=crust_mask(im,234,208,49)
    label=labels_for(im)
    counts=np.bincount(label[gold])[1:]
    if not len(counts) or counts.max()<180:return
    v,u=np.where(gold&(label==1+counts.argmax()))
    p=metric(u+.5,v+.5,.102).T
    angles=np.arange(-.6,.61,.01)
    x=np.array([np.cos(angles),np.sin(angles)]).T@p
    support=abs(np.exp(x*(2j*pi/.027)).mean(1))
    i=support.argmax()
    if support[i]<.15: return
    yaw=angles[i]
    across,along=axes(yaw)
    edge=np.quantile(x[i],.01)+.004
    line=along@p[:,abs(x[i]-edge)<.0055]
    if len(line)<=50 or np.ptp(line)<=.085:return
    base=edge*across+(np.quantile(line,.99)-.055)*along

    # Keep the source and slot axes distinct across both deliveries.
    o,angle,d,z,distance=rim
    x,y=axes(angle)
    exchanged=False
    for offset in (d,-d):
        mouth=o+offset*x
        # Move the leading end out of the rack first, including on the
        # exchange route. Fall back to the opposite edge if it is hidden.
        p,opened=bread_pickup(im,base,across,along,offset<0,exchanged)
        if p is None:return
        # At full reach a steep approach can deflect an upright slice.
        # Try the closer top-edge projection before changing hands.
        crust=metric(*uv(*p,.102),.122)
        start=crust if exchanged else p
        for direct,pitch,src in [(True,.55,start),(True,.70,start),
                                 (True,.70,crust),(False,.59,crust),
                                 (True,.82,start),(True,.92,start)]:
            args=mouth,y,angle,z,yaw,src,direct,pitch
            plan=toast_flight(*args,0,opened)
            if plan:break
        else:return

        exchanged=not direct
        pickup,carry,lower=plan
        view=yield m.take(pickup)
        correction=0.
        if direct:
            hover=yield m.take(carry)
            # Locate the near lower corner before releasing the bread.
            u,v=np.rint(uv(*(mouth-.052*y),z+.026)).astype(int)
            if 12<=u<628 and 18<=v<462:
                j,i=np.where(crust_mask(hover[v-18:v+18,u-12:u+12],211,160,20))
                if len(i)>=20:
                    bottom=j.max()
                    ray=metric(u-11.5+i[j>=bottom-2].mean(),v-18.5+bottom)+RAY
                    L=mouth+RAY
                    # Project into the slice's vertical plane. Bound depth with the known lift.
                    normal=ray@x
                    if abs(normal)>=.09:
                        height=.543-z
                        scale=np.clip((L@x)/normal,(height-.043)/.543,(height-.018)/.543)
                        relative=(scale*ray-L)@y
                        correction=np.clip(-.052-relative,-.012,.014)
                        # The visible corner can lie several mm off the center plane.
                        # If it projects outside the shorter mouth and still grazes the lip
                        # after alignment, center it using the nominal lift instead.
                        front=((height-.026)/.543*ray-L)@y
                        if d>.028 and front<-.062 and front+correction<-.055:
                            correction=min(-.051-front,.030)
        else:
            _,carry,lower=toast_flight(*args,toast_shift(view)) or plan
            m.follow(carry)
        descent=lower(correction)
        if not descent and correction>.014:descent=lower(.014)
        im=yield m.park(descent or lower(0))

        if not direct:continue
        contact=o+(offset+.003)*x
        # Look for exposed crust across the far half of the slot, projecting
        # to a plane 50 mm above the opening.
        gold=crust_mask(im,220,180,24)
        # Require bread at the proposed regrasp as well as the high edge.
        i,j=np.rint(uv(*(contact+.021*y),z+.044)).astype(int)
        if gold[j-3:j+4,i-4:i+5].sum()<32:continue
        v,u=np.where(gold)
        delta=metric(u+.5,v+.5,z+.05)-o-offset*x
        reach=delta@y
        if ((abs(delta@x)<.023)&(reach>.021)&(reach<.065)).sum()<=60:continue

        # A slice caught on the front lip leans back into the slot. Grasp
        # above the divider, lift the low corner clear, then rotate upright.
        poses=[
            (.021,.129,0,.55,27),(.021,.044,0,.55,20),
            (.021,.044,0,.09,15),(.021,.044,0,.09,5),
            (.023,.102,0,.09,19),(-.002,.109,.50,.09,24),
            (-.002,.026,.50,.09,26),(-.002,.026,.50,.41,14),
            (-.002,.121,.50,.41,18)]
        for pitch in (.35,.50,.65):
            plan=joint_path((cross_grip(1,contact+dy*y,z+dz,y,x,pitch+turn,g),n)
                            for dy,dz,turn,g,n in poses)
            if plan:
                im=yield m.park(plan,1)
                break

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
    if not (bottle:=ranked((-(h+.035*q),x,y,h,r) for x,y,h,r,w,q in V
                           if h>max(.14,4*w) and r<.8*w)):return
    _,x,y,h,r=bottle
    if not (cup:=ranked((-q,a,b,c) for a,b,c,R,_,q in V
                        if R>1.5*r and c<.75*h and gap_xy((a,b),(x,y))>.085)):return
    _,a,b,c=cup
    s=1 if x>0 else -1
    d,D=cost(s,(x,y)),cost(s,(a,b))
    if min(d,D)<.2:return
    g=jaw(1.8*r)
    z=h-.05
    o=.3*s
    # Side grasp, then pivot upstream of the rim to allow for the jet.
    path=[(x-.07*(x-o)/d,y-.07*(y+.45)/d,z,1,22,0),(x,y,z,1,14,0),
          (x,y,z,g,15,0),(x,y,z+c+.04,g,30,0)]
    for i,t in cycle(0,1,81,61):
        u=ease(t,-s*2.52)
        f=asin(.073*sin(u)/D)
        A=atan2(b+.45,a-o)+f
        H=c+.045+h*max(0,cos(u))**2-.05*cos(u)
        reach=D*cos(f)
        path.append((o+reach*cos(A),reach*sin(A)-.45,H,g,35 if not i else 21 if i==81 else 1,u))
    plan=[spin(s,*p,1.5707) for p in path]
    yield m.take(plan+[(q,n) for (q,_),n in zip(plan[3::-1],(30,24,11,11))],s)


def stack(m,im):
    bowls='bowls' in m.text
    parts=list(dishes(im) if bowls else blocks(im))[:3]
    if len(parts)!=3:return
    d=middle(parts)
    rim=.95*d if bowls else 0
    def contact(p,r):
        return p[0],p[1]-r
    # Zero offset ranks centers. A positive rim offset ranks bowl contacts.
    def reach(p,r=rim):
        return max(one_arm(contact(p,r),contact(q,.95*q[2]) if r else q) for q in parts)
    base=min(parts,key=lambda p:(reach(p,0),p[1]))
    distance=reach(base)
    if distance>(.55 if bowls else .50):
        factor=1+bowls
        slack,target,_=max(supports([(factor*r,x,y) for x,y,r in parts],factor*d,rim))
        if not bowls or slack>=.025 and reach(target)<distance-.075:
            base=target
    first=len(base)!=2
    if first:parts.remove(base)
    retries=1+first
    for level,p in enumerate(sorted(parts,key=lambda p:-p[1]),first):
        if bowls:
            # The three levels are 6 mm, 72 mm and 72+24 mm.
            z,w,h=.52*d,.001,(.006,.072,.096)[level]
            src=*contact(p,.95*p[2]),z,pi/2
            dst=*contact(base,rim),z+h,pi/2
        else:
            w=d
            src=*p[:2],.017,0
            dst=*base[:2],.022+level*d,0
        if rows:=m.transfer(src,dst,w):
            im=yield rows
            if retries:
                for q in (dishes(im,True) if bowls else cubes(im)):
                    if gap_xy(q,p)<d and gap_xy(q,base)>1.2*d:
                        src=*contact(q,.94*q[2] if bowls else 0),.44*d if bowls else .015,pi/2
                        if rows:=m.transfer(src,dst,w if bowls else w*.87):
                            im=yield rows
                            retries-=1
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
    if number:
        goals=pads(im)
        items=sorted(glyphs(im,goals),reverse=True)
        relays=[None]*len(goals)
    else:
        items=sorted(dolls(im))
        if len(items)!=5:return
        goals,relays=doll_row(items)
    if len(items)!=len(goals):return
    for (key,x,y,z,a,w),goal,relay in zip(items,goals,relays):
        start=x,y,z,a
        if gap_xy(start,goal)<.015:continue
        # Limit the turn on the way to the pad. A seven is held
        # across its diagonal stroke, not across its top bar.
        face=np.clip(a,-.38,.38) if number and key!=7 and .61<abs(a)<1.18 else a
        end=*goal,z+.008,face
        # Put the load down in shared reach before switching hands.
        # Grip and shoulder clearance are invariant across a relay.
        pace=1.55 if number else 1.37 if key>.078 else 1
        tall=not number and z<.84*key
        narrow=tall and key>.054
        for b in [(*relay,z+.005,a),end] if relay else [end]:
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
            if b!=end:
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
