"""Table frame in metres (z=0 at the surface), angles in radians."""

from math import acos, asin, atan2, cos, hypot, pi, sin, sqrt


def xy(u, v, z=0):
    """Intersect head-camera rays (column, row) with a horizontal plane."""
    f = 6400 / 22.212
    c = sqrt(.75)
    h = (240. - v) / f
    d = (.543 - z) / (c - .5*h)
    return (u - 320.)*d/f, (.5 + c*h)*d - .41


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
    a, b, tool = .264, hypot(.245, .056), .2417
    if tilt is None:
        tilt = 0
        if hypot(r, z + tool) > a + b:
            d = hypot(r, z)
            if d > a + b + tool:
                return None
            tilt = atan2(z, r) + asin(min(1, (d*d + tool**2 - (a+b)**2)/(2*d*tool)))
    if not -pi/2 < tilt < pi/2:
        return None
    r, z = r - tool*sin(tilt), z + tool*cos(tilt)
    k = (a*a + b*b - r*r - z*z)/(2*a*b)
    if not abs(k) <= 1 + 1e-12:
        return None
    angle = acos(max(-1, min(1, k)))
    shoulder = pi - atan2(z, r) - atan2(b*sin(angle), a - b*cos(angle))
    elbow = angle - atan2(.056, .245)
    wrist = shoulder - elbow - pi/2 + tilt
    roll = atan2(sin(base - yaw), cos(base - yaw)*cos(tilt))
    if abs(roll) <= 3.14:
        return [base, shoulder, elbow, wrist, 0, roll, grip]

import numpy as np
import cv2
from math import ceil

REST = np.array([[0.]*6+[1.]]*2)
CLEAR = REST.copy()
CLEAR[:,0] = .8,-.8
CLEAR[:,2] = .11

def uv(x,y,z=0):
    h,t=.543-z,y+.41
    f=(6400/22.212)/(.5*t+sqrt(.75)*h)
    return 320+x*f,240+(.5*h-sqrt(.75)*t)*f

def jaw(width):
    return min(1,max(.14,(width+.011)/.108))

def cost(side,p):
    return hypot(p[0]-.3*side,p[1]+.45)

def pick_path(s,a,b,w,over,directed,margin=.24):
    # Plan the complete traverse before closing either hand.
    g=jaw(w)
    opened=min(1,g+(.52 if w<.005 else margin))
    poses=[]
    for p in (a,b):
        x,y,z,angle=p
        contact=z
        for _ in range(3):
            low=ik(s,x,y,contact,angle,opened)
            if low is None:
                return
            pitch=low[3]-low[1]+low[2]+pi/2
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
        if high is None:
            return
        poses.extend([high,low])
    if not directed:
        turns=[j*pi for j in range(-2,3) if all(abs(q[5]+j*pi)<=3.14 for q in poses)]
        turn=min(turns,key=lambda d:abs(poses[0][5]+d)+abs(poses[2][5]+d))
        for q in poses:
            q[5]+=turn
    up,src,out,dst=poses
    if abs(up[5]-out[5])>pi+.01:
        return
    def closed(q):
        return q[:6]+[g]
    tall=w>.055
    carry=max(14,ceil(84*hypot(a[0]-b[0],a[1]-b[1]))) if tall else 14
    return [(up,12),(src,7),(closed(src),9 if tall else 6),(closed(up),14 if tall else 9),
            (closed(out),carry),(closed(dst),12 if tall else 8),(dst,6),(out,8)]

class Motion:
    def __init__(self):
        self.q=REST.copy()
        self.moves=[]

    def go(self,targets,n=1):
        goal=self.q.copy()
        for s,q in targets.items():
            goal[(s+1)//2]=q
        delta=goal-self.q
        n=max(n,ceil(abs(delta[:,:6]).max()*10))
        u=np.arange(1,n+1).reshape(-1,1,1)/n
        self.moves.extend(self.q+u*u*(3-2*u)*delta)
        self.q=goal

    def take(self):
        actions,self.moves=self.moves,[]
        return np.asarray(actions).reshape(-1,14).tolist()

    def park(self,home=False):
        q=REST if home else CLEAR
        self.go({-1:q[0],1:q[1]},10)
        self.go({},2)
        return self.take()

    def transfer(self,a,b,width,clearance=.075,directed=False,side=None,pace=1,margin=.24):
        if not 0<width<.084:
            return
        height=max(a[2],b[2])+clearance
        for s in ([side] if side else sorted((-1,1),key=lambda i:max(cost(i,a),cost(i,b)))):
            plan=pick_path(s,a,b,width,height,directed,margin)
            if plan:
                for i,(q,n) in enumerate(plan):
                    self.go({s:q},ceil(n*pace) if 2<=i<=5 else n)
                return s

def objects(im):
    v,u=np.ogrid[:480,:640]
    x,y=xy(u,v)
    h,s,a=cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))
    # Low chroma connected to the frame belongs to the robot.
    gray=s.astype(np.uint16)*a<22*255
    _,l=cv2.connectedComponents(gray.astype('uint8'))
    arm=(l>0)&np.isin(l,np.r_[l[-1],l[:,0],l[:,-1]])
    arm=cv2.morphologyEx(arm.astype('uint8'),cv2.MORPH_CLOSE,None,iterations=6)
    # Keep bright faces touching a finger. Reject wood and thin seams.
    f=((h<4)|(h>13)|gray)&(abs(x)<.67)&(y<.47)&(y>-.41)&((arm==0)|(a>230))
    return cv2.morphologyEx(f.astype('uint8'),cv2.MORPH_OPEN,None)>0

def rims(im):
    """Horizontal circle proposals (u, v, horizontal pixel radius, support)."""
    # Parallel planes differ only in scale and translation after rectification.
    m = np.float32([[0,0], [0,480], [640,0], [640,480]])
    A = cv2.getPerspectiveTransform(m, np.float32(xy(*m.T)).T*500 + np.float32([400,160]))
    top = cv2.warpPerspective(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY), A, (800,500))
    top = cv2.GaussianBlur(top, (3,3), .85)
    circles = cv2.HoughCircles(top, cv2.HOUGH_GRADIENT_ALT, 1, 12, param1=100,
                               param2=.75, minRadius=6, maxRadius=56)
    if circles is None:
        return []
    j,i = np.nonzero(cv2.Canny(top, 20, 50))
    gx,gy = [cv2.Sobel(top, cv2.CV_32F, 1-k, k)[j,i] for k in range(2)]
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
        x,y,z = np.linalg.lstsq(np.array([2*t,2*s,np.ones_like(t)]).T, t*t+s*s, rcond=None)[0]
        if hypot(x,y)>4:
            continue
        a,b,r = a+x,b+y,sqrt(z+x*x+y*y)
        t,s = t-x,s-y
        near = abs(np.hypot(t,s)-r)<1.5
        # Reward arc coverage and discount strong edges crossing the opening.
        angle = np.arctan2(t[near],s[near])
        q = len(np.unique(np.floor(angle*12/pi)%24))/24
        q -= np.sum((np.hypot(i-a,j-b)<.75*r) & (g>120))/(16*r)
        if q>=.6:
            (u,v),(w,_) = cv2.perspectiveTransform(np.array([[[a,b],[a+r,b]]]), np.linalg.inv(A))[0]
            if 0<=u<640 and 0<=v<480:
                out.append((float(u),float(v),float(w-u),float(q)))
    return sorted(out, key=lambda p:-p[3])

def faces(im,z):
    # L1 and L2 gradients bridge different gaps in the silhouette.
    b=cv2.GaussianBlur(im,(3,3),0)
    e=cv2.Canny(b,80,170)|cv2.Canny(b,80,170,L2gradient=True)
    a=np.arange(90)*pi/90
    u=np.array([np.cos(a),np.sin(a)])
    out=[]
    for c in cv2.findContours(e,1,2)[0]:
        if cv2.contourArea(c,True)<35: continue
        r=c[:,0].T
        p=np.float32(xy(*r,z)).T
        _,(w,h),_=cv2.minAreaRect(p)
        if min(w,h)<.012 or max(w,h)>.12: continue
        q=cv2.contourArea(p)/(w*h)
        if q<.38: continue
        # A vertical prism must fit projections at both heights. Skip this
        # correction for an already boxy, compact top.
        t=p@u
        g=t if q>.88 and max(w,h)<1.25*min(w,h) else np.array(xy(*r)).T@u
        l=np.maximum(t.min(0),g.min(0))
        h=np.minimum(t.max(0),g.max(0))
        d=h-l
        if d.min()<.012: continue
        j=np.argmin(d[:45]*d[45:])
        k=j+45
        if d[j]<d[k]: j,k=k,j
        if d[j]>2.4*d[k]: continue
        x,y=u[:,[j,k]]@(h+l)[[j,k]]/2
        out.append((x,y,d[j],d[k],a[j],q))
    return out

def pieces(im,minimum=90):
    for c in sorted(cv2.findContours(objects(im).astype('uint8'),0,2)[0],key=cv2.contourArea,reverse=True):
        m=cv2.moments(c)
        if m['m00']>=minimum:
            yield m['m10']/m['m00'],m['m01']/m['m00'],c[:,0]

def cubes(im):
    for u,v,c in pieces(im):
        p=np.array(xy(*c.T))
        # In a rectified footprint one sees the top and two side faces.
        mid=(p.min(1)+p.max(1))/2
        w=np.ptp(p,1)/(1+abs(mid+[0,.41])/.543)
        if .018<w.min() and w.max()<min(.055,w.min()*1.25):
            d=w.mean()+.001
            x,y=mid-(mid+[0,.41])*(d/1.086)
            yield x,y,d

def tabletop(im):
    p=np.float32([[0,0],[640,0],[0,480],[640,480]])
    origin=np.array([360,264])
    transform=cv2.getPerspectiveTransform(p,np.float32(np.array(xy(*(p.T+.5))).T*650+origin))
    return cv2.warpPerspective(im,transform,(720,430))

def roofs(im,prior=.032):
    top=tabletop(im)
    g=cv2.GaussianBlur(top,(3,3),.66)
    a,b=[np.minimum(135,np.max(abs(cv2.Sobel(g,cv2.CV_32F,1-i,i)),2)) for i in (0,1)]
    scores=np.zeros_like(a)
    sides=scores.copy()
    for r in range(8,16):
        w=r*2/650
        d=w/(1+w/.543)
        if abs(d-prior)>.008:continue
        vertical=cv2.boxFilter(a,-1,(1,2*r-4))
        horizontal=cv2.boxFilter(b,-1,(2*r-4,1))
        A=np.stack([np.roll(src,i*r,ax) for ax,src in enumerate([horizontal,vertical]) for i in (-1,1)])
        v=A.mean(0)+.33*A.min(0)-abs(d-prior)*2600
        sel=v>scores
        scores[sel]=v[sel]
        sides[sel]=d
    y,x=np.where((scores>39)&(scores==cv2.dilate(scores,np.ones((23,23),'uint8'))))
    out=[]
    for i,j in zip(x,y):
        if not 20<i<700 or not 30<j<385:continue
        d=sides[j,i]
        a=(i-360)/650*(1-d/.543)
        b=((j-264)/650+.41)*(1-d/.543)-.41
        out.append((float(scores[j,i]),float(a),float(b),float(d)))
    return sorted(out,reverse=True)

def blocks(im):
    # A dyed or textured cube can blend with the grain of the table.
    # Use square edge support at the scale of the other solid pieces.
    candidates=list(cubes(im))
    d=np.median([p[2] for p in candidates]) if candidates else .033
    group=[]
    for score,x,y,w in roofs(im,d):
        if score<95:break
        if all(hypot(x-i,y-j)>d for i,j,_ in group):
            group.append((x,y,w))
            if len(group)==3:break
    if len(group)==3:
        d=np.median([w for _,_,w in group])+.001
        return [(x,y,d) for x,y,w in group]
    return candidates

def dish_centers(im):
    circles=[]
    for u,v,r,q in rims(im):
        x,y=xy(u,v)
        d=xy(u+r,v)[0]-x
        if .046<d<.11:circles.append((x,y,d))
    def distinct(a,b):
        return hypot(a[0]-b[0],a[1]-b[1])>.07
    if len(circles)==3 and all(distinct(p,s) and abs(p[2]-s[2])<.011
                               for j,p in enumerate(circles) for s in circles[:j]):
        return circles
    # The closest part of the silhouette can be a side wall. The far
    # edge and span transverse to the viewing ray belong to the rim.
    found=[]
    for u,v,c in pieces(im,640):
        p=np.float32(xy(*(c.T+.5))).T.copy()
        center,r=cv2.minEnclosingCircle(p)
        if r>.14 or r<.043 or cv2.contourArea(p)<.66*pi*r*r:continue
        along=np.array(center)+[0,.41]
        along/=hypot(*along)
        cross=np.array([-along[1],along[0]])
        l=p@cross
        d=np.ptp(l)/2
        if not .045<d<.11:continue
        x,y=along*((p@along).max()-d)+cross*((l.max()+l.min())/2)
        best=min(circles,key=lambda t:hypot(x-t[0],y-t[1])+abs(d-t[2]),default=None)
        if best and hypot(x-best[0],y-best[1])<.011 and abs(d-best[2])<.008:
            found.append(best)
        else:
            found.append((x,y,d))
    return found if len(found)>=len(circles[:3]) else circles

def dishes(im):
    for x,y,d in dish_centers(im):
        f=1-.62*d/.543
        yield f*x,f*(y+.41)-.41,d*f

def doll_group(im):
    h,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))
    # Estimate whether the tabletop itself reaches the yellow part of
    # the spectrum. In that lighting demand stronger chroma or contrast.
    amber=(h>11)&(h<23)&(s>44)&(v>91)&(v<182)
    cast=np.mean(amber[155:314,85:555])>.08
    if cast:
        mask=((h>=19)&(v>180)&(s>110))|((h>24)&(s>90))|(h<3)|(v<76)|((s<57)&(v>193))
    else:
        mask=((h>=15)|(h<3)|((h>=12)&(v>150))|(v<66)|(s<35))
    mask=cv2.morphologyEx(mask.astype('uint8'),cv2.MORPH_CLOSE,None,iterations=2 if cast else 1)
    mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,None)
    pieces=[]
    for c in cv2.findContours(mask,0,1)[0]:
        x,y,w,t=cv2.boundingRect(c)
        if 9<w<138 and 9<t<130 and cv2.contourArea(c)>74 and x>12 and x+w<628 and y>135 and y+t<383:
            a,b=xy(x+w/2,y+t/2)
            if abs(a)<.59 and -.36<b<.13:pieces.append(c[:,0])
    return pieces

def doll_shape(c):
    p=np.array(xy(*(c.T+.5))).T+[0,.41]
    o=(p.min(0)+p.max(0))/2
    e=o/max(.1,hypot(*o))
    w=np.ptp(p@[-e[1],e[0]])
    return w,np.ptp(p@e),o

def untangle(cs):
    # Prefer a separating chord between two deep opposing notches.
    # Compare splits by regularity of the resulting size sequence.
    best=1.2
    selected=cs
    for k,c in enumerate(cs):
        if len(c)<55 or cv2.contourArea(c)<140:continue
        # A beak or shoulder can hide a join from the convex hull.
        # Probe inward bends on two local chords and keep separated peaks.
        bend=np.zeros(len(c))
        for reach in (7,14):
            a=c-np.roll(c,reach,0)
            b=np.roll(c,-reach,0)-c
            depth=(a[:,0]*b[:,1]-a[:,1]*b[:,0])/np.maximum(.1,np.linalg.norm(a+b,axis=1))
            bend=np.maximum(bend,depth)
        bend=np.convolve(bend,[.2,.6,.2],'same')
        points=[]
        for j in np.argsort(-bend):
            if bend[j]<1.8 or len(points)>=8:break
            if all(hypot(*(c[j]-c[i]))>7 for i in points):points.append(j)
        for n,i in enumerate(points):
            for j in points[:n]:
                u,v=c[i],c[j]
                dx,dy=u-v
                if hypot(dx,dy)>50:continue
                side=(np.arange(len(c))-i)%len(c)<(j-i)%len(c)
                if not 21<side.sum()<len(c)-21:continue
                candidate=cs[:k]+cs[k+1:]+[c[side],c[~side]]
                shapes=list(map(doll_shape,candidate))
                widths=np.sort([w for w,h,o in shapes])
                aspect=[h/max(.001,w) for w,h,o in shapes]
                if min(aspect)<.9 or max(aspect)>3.5:continue
                e=np.sum(abs(widths/widths[-1]-np.linspace(1/3,1,5)))+.001*hypot(dx,dy)
                e+=.4*np.std([(a-.98)/max(.1,hypot(*o)) for a,(_,_,o) in zip(aspect,shapes)])
                if e<best:best,selected=e,candidate
    return selected

def dolls(im):
    cs=doll_group(im)
    if len(cs)==4:cs=untangle(cs)
    # Width perpendicular to the eye ray varies less with height
    # than a fitted circle. Tall bodies project further from the eye.
    shapes=list(map(doll_shape,cs))
    shapes=[(w,h,o) for w,h,o in shapes if .022<w<.166 and .84*w<h<3.6*w]
    if len(shapes)>5:
        # Find a coherent family using regular growth and similar proportions.
        widths=np.array([w for w,h,o in shapes])
        ratios=np.array([(h/w-1)/max(.16,hypot(*o)) for w,h,o in shapes])
        best=float('inf')
        for w,c in zip(widths,ratios):
            errors=abs(widths/w-np.linspace(1/3,1,5)[:,None])+.07*abs(ratios-c)
            ids=errors.argmin(1)
            score=errors.min(1).sum()
            if len(set(ids))==5 and score<best:
                best,group=score,ids
        if best==float('inf'):return
        shapes=[shapes[i] for i in group]
    if not shapes:return
    tall=np.median([(h-w)/(w*max(.12,hypot(*o))) for w,h,o in shapes if w>.004])>1.9
    for w,h,o in shapes:
        d=w/(1+1.3*w)
        if not .021<d<.13:continue
        x,y=o*(1-(1.76 if tall else 1.24)*d)-[0,.41]
        yield d,x,y,(.77 if tall else .93)*d,0,min(.072,.65*d)

def fold(m,im):
    # The two deepest notches between sleeves and trunk define the fold axes.
    for hem in (False,True):
        c=max(cv2.findContours(objects(im).astype('uint8'),0,1)[0],key=cv2.contourArea,default=None)
        if c is None or cv2.contourArea(c)<4000: return
        p=np.array(xy(*c[:,0].T,.003)).T
        if not hem:
            try: d=cv2.convexityDefects(c,cv2.convexHull(c,returnPoints=False))
            except cv2.error: return
            if d is None or len(d)<2: return
            a,b=sorted(p[d[d[:,0,3].argsort()[-2:],0,2]],key=lambda r:r[0])
            w=np.linalg.norm(b-a)/2
            if not .07<w<.19: return
            o=(a+b)/2
            x,y=(b-a)/(2*w)
            R=np.array([[x,y],[-y,x]])
        q=(p-o)@R.T
        arms={}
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
            arms[s]=np.array([a,b])@R+o,atan2(y,x)+s*t
        plan=[]
        def move(f,z,g,n,sides=(-1,1)):
            targets={}
            for s in sides:
                (a,b),t=arms[s]
                j=ik(s,*(a+f*(b-a)),z,t,g)
                if j is None: return False
                targets[s]=j
            plan.append((targets,n))
            return True
        if not move(0,.085,.64,22) or not move(0,.0125,.64,16): return
        move(0,.0125,0,12)
        move(0,.0125,0,5)
        # Reflect the cuffs past one another in turn. Lift the hem as a pair.
        for sides in (((-1,1),) if hem else ((-1,),(1,))):
            height=(.46 if hem else .38)*min(np.linalg.norm(b-a) for (a,b),t in arms.values())
            for angle in np.linspace(0,pi,79 if hem else 71)[1:]:
                f=.5-.5*cos(angle)
                if not move(f,.0125+.026*f+height*sin(angle),0,1,sides): return
            move(1,.0385,0,2,sides)
            move(1,.0385,.64,9,sides)
            if not move(1,.105,.64,12,sides): return
            if sides==(-1,) and not move(.25,.105,.64,12,sides): return
        for step in plan: m.go(*step)
        im=yield m.park() if not hem else m.take()

def hinge_pose(im,pad):
    mask=objects(im)&((np.ptp(im,axis=2)<25)==pad)
    n,l,stats,_=cv2.connectedComponentsWithStats(mask.astype('uint8'))
    best=.026
    pose=None
    for i in range(1,n):
        if not 130<stats[i,4]<2200: continue
        v,u=np.nonzero(l==i)
        # A top pixel must project back into the same footprint.
        p=np.array(xy(u+.5,v+.5,.001 if pad else .016)).T
        a,b=uv(*p.T)
        p=p[l[b.astype(int),a.astype(int)]==i]
        if len(p)<100: continue
        c,(w,h),t=cv2.minAreaRect(np.float32(p))
        t=t*pi/180+(h>w)*pi/2
        d=np.array([cos(t),sin(t)])
        # The centroid lies towards the crossbar. Point down the stem.
        if (p.mean(0)-c)@d>0:
            t+=pi
            d=-d
        x=(p-c)@d
        y=(p-c)@[-d[1],d[0]]
        e=abs(max(w,h)-.082)+abs(min(w,h)-.063)+abs(x.mean()+.011)
        e+=.1*np.mean((x>-.015)&(abs(y)>.012))
        if e<best:
            best=e
            pose=np.array([*c,t])
    return pose

def pivot_fit(im,pad):
    # Fallback for clipped bars, or a gray pad touching a robot mask.
    v,u=np.ogrid[:480,:640]
    x,y=xy(u,v)
    chroma=np.ptp(im,axis=2)
    if pad:
        value=im.max(2)
        mask=(chroma<25)&(value>85)&(value<195)
    else:
        mask=objects(im)&(chroma>25)
    mask&=(abs(x)<.58)&(abs(y)<.37)
    n,l,stats,_=cv2.connectedComponentsWithStats(mask.astype('uint8'))

    def sample(image,z):
        u,v=uv(center[0]+g,center[1]+g[:,None],z)
        return cv2.remap(image,np.float32(u-.5),np.float32(v+0*u-.5),cv2.INTER_NEAREST)

    def rectangle(f,h,w):
        return f[h:,w:]-f[:-h,w:]-f[h:,:-w]+f[:-h,:-w]

    best=.74
    pose=None
    z=.001 if pad else .016
    g=np.arange(-40,41)*.002
    for i in range(1,n):
        if not 135<stats[i,4]<1700: continue
        v,u=np.nonzero(l==i)
        x,y=xy(u+.5,v+.5,z)
        a,b=uv(x,y)
        p=np.array([x,y]).T[mask[b.astype(int),a.astype(int)]]
        if len(p)<100: continue
        center=p.mean(0)
        if np.max(abs(p-center))>.11: continue
        # On a 2 mm grid, require support at the top and bottom of the prism.
        component=np.uint8(l==i)
        support=np.float32(sample(component,z)&sample(component,0))
        area=support.sum()
        if not 310<area<1030: continue
        for j in range(0,360,2):
            M=cv2.getRotationMatrix2D((40,40),j,1)
            f=cv2.integral(cv2.warpAffine(support,M,(81,81)))
            # Count pixels in a cap and adjoining stem at all offsets.
            cap=rectangle(f,30,10)[:,:-30]
            stem=rectangle(f,10,30)[10:-10,10:]
            _,hits,_,(u,v)=cv2.minMaxLoc(cap+stem)
            score=2*hits/(area+600)
            if score>best:
                best=score
                offset=np.array([u-20.5,v-25.5])@M[:,:2]
                pose=np.array([*(center+.002*offset),j*pi/180])
    return pose

def hinge_path(a,b,f=1,high=.08):
    d=b-a
    d[2]=(d[2]+pi)%(2*pi)-pi
    r=hypot(*d[:2])
    if r<.006 and abs(d[2])<.09: return
    for s in sorted((-1,1),key=lambda i:max(cost(i,a),cost(i,a+f*d))):
        # Slide along a level path. Clear the fingers before turning away.
        def at(t,z=.015,g=jaw(.014)):
            x,y,w=a+t*d
            return ik(s,x,y,z,0,g,0),w
        u=np.linspace(0,1,16+int(f*max(r*165,abs(d[2])*26)))
        path=[at(0,high,.55),at(0,.015,.55)]
        path+=[at(f*t*t*(3-2*t)) for t in u]
        path+=[at(f,.015,.55),at(f,high,.55)]
        if any(q is None for q,w in path): continue
        roll=np.array([q[0]-w-pi/2 for q,w in path])
        roll-=pi*round((roll.max()+roll.min())/(2*pi))
        if abs(roll).max()>3.13: continue
        for (q,w),t in zip(path,roll): q[5]=t
        return s,[q for q,w in path]

def pivot_path(a,b):
    delta=b-a
    delta[2]=(delta[2]+pi)%(2*pi)-pi
    if hypot(*delta[:2])<.006 and abs(delta[2])<.09: return
    # Check both legs before committing to a change of hands. If the
    # midpoint is out of reach, approach the middle nearer the two bases.
    middle=a+.5*delta
    for high in (.08,.045):
        direct=hinge_path(a,b,1,high)
        if direct: return direct
        if hinge_path(middle,b,1,high):
            half=hinge_path(a,b,.5,high)
            if half: return half
        bridge=np.array([0,min(-.15,middle[1]),middle[2]])
        if hinge_path(bridge,b,1,high):
            first=hinge_path(a,bridge,1,high)
            if first: return first

def nudge(m,im):
    pad=pivot_pose(im,True)
    if pad is None: return
    for _ in range(2):
        a=pivot_pose(im,False)
        if a is None: return
        plan=pivot_path(a,pad)
        if not plan: return
        s,path=plan
        for q,n in zip(path,[14,8,7]+[1]*(len(path)-5)+[6,8]):
            m.go({s:q},n)
        im=yield m.park()

def vessels(im, neck=False):
    """Upright vessels as (x,y,height,rim radius,base radius,support) in metres."""
    # Along the projected vertical axis, the near silhouette ends one base radius past the foot.
    f=cv2.morphologyEx(objects(im).astype('uint8'),cv2.MORPH_CLOSE,None,iterations=2)
    for u,v,r,q in rims(im):
        x,y=xy(u,v)
        R=xy(u+r,v)[0]-x
        y+=.41
        d=hypot(x,y)
        if d<.1:continue
        def edge(s,t,gap=1):
            a,b=uv(x*(1-s/d)+y*t/d,y*(1-s/d)-x*t/d-.41)
            ray=f[b.round().astype(int).clip(0,479),a.round().astype(int).clip(0,639)]
            if gap>1:
                return np.argmax(np.convolve(ray,np.ones(gap),'valid')==0)
            return np.argmin(ray)
        l=.003*edge(np.arange(150)*.003,0)
        w=.002*min(edge(l-.04,k*np.arange(50)*.002) for k in (-1,1))
        # A printed label can split the silhouette. The rim still gives
        # a width estimate for a straight-sided cup.
        if neck:
            e=.003*edge(-np.arange(150)*.003,0)
            if w<.6*R and .75*R<e<1.3*R:
                w=.93*R
        z=.543*(l-w)/d
        # A label can also interrupt the ray down the front wall. For
        # a supported rim, require sustained background past the foot.
        if neck and z<.03 and q>.8 and .75*R<e<1.3*R and .02<R<.06:
            foot=.003*edge(np.arange(150)*.003,0,round(.8*R/.003))
            if l<foot<4*R and foot<d:
                # Straight walls imply w=R*(1-z/.543) at the foot.
                z=.543*(foot-R)/(d-R)
                w=R*(1-z/.543)
        if .03<z<.32 and .01<w<.09:
            X,Y=xy(u,v,z)
            yield X,Y,z,R*(1-z/.543),w,q
            if neck:
                # A shoulder ring or collar can survive when the mouth is
                # missed. Follow its axis up to a narrower terminal section.
                if e>max(.06,2*R):
                    t=.002*min(edge(.04-e,k*np.arange(50)*.002) for k in (-1,1))
                    h=.543*(l-w+e-.9*t)/(d+e-.9*t)
                    r=t*(1-h/.543)
                    if .009<r<.65*w and .15<h<.32:
                        yield X,Y,h,r,w,.65*q

def pads(im):
    # Keep rims supported by a row of similar circles. A separate silhouette
    # center recovers isolated discs whose textured rims are too weak.
    circles = []
    for u,v,r,q in rims(im):
        if .034 < xy(u+r,v)[0]-xy(u,v)[0] < .046:
            circles.append(xy(u,v,.003))
    for u,v,c in pieces(im,300):
        p = np.float32(xy(*c.T,.003)).T
        area = cv2.contourArea(p)
        if not .0036 < area < .0065:
            continue
        _,radius = cv2.minEnclosingCircle(p)
        if area > .75*pi*radius**2:
            point = xy(u,v,.003)
            if all(hypot(point[0]-x,point[1]-y)>.025 for x,y in circles):
                circles.append(point)
    # A pad can be partly hidden. Extend a row one adjacent center at a time.
    rows = []
    for x,y in sorted(circles):
        prefix = max((row for row in rows
                      if .069 < x-row[-1][0] < .104 and abs(y-row[-1][1]) < .012),
                     key=len, default=[])
        rows.append(prefix+[(x,y)])
    return max((row for row in rows if len(row)>1),key=len,default=[])


def stroke_digit(contours, bright, width, height, center, rotation, offset):
    # The brighter cut can expose holes filled in by the shaded inner walls.
    def local(c):
        p = np.float32(xy(*(c[:,0]+offset).T,.012)).T
        return ((p-center)@rotation).T

    outline = max(contours,key=cv2.contourArea)
    area = cv2.contourArea(outline)
    x,y = local(outline)

    def holes(cut):
        result = []
        for c in cut:
            a = cv2.contourArea(c, True)
            if a>max(3,.012*area):
                hx,hy = local(c).mean(1)
                if abs(hx)<.25*width and abs(hy)<.30*height:
                    result.append((a,hy/height))
        return sorted(result,reverse=True)

    openings = holes(contours)
    exposed = holes(bright)
    # Compare the two lobes within the same brightness cut. The open
    # tail of a six or nine can leave a smaller false hole in shadow.
    for group in (openings, exposed):
        if len(group)>1:
            size,dy = group[0]
            if any(a>.66*size and abs(dy-h)>.22 for a,h in group[1:]):
                return 8
    if openings:
        size,dy = openings[0]
        # A four has a narrow crown and an opening near the crossbar.
        if np.ptp(x[y>.25*height])<.65*width and dy<.05:
            return 4
        if abs(dy)<.10 and size>.15*area:
            return 0
        # Small enclosed regions can also occur in the bends of a three
        # or five. Confirm a small opening at the stricter brightness cut.
        if (not exposed and size>.08*area) or any(abs(dy-h)<.08 for a,h in exposed):
            if abs(dy)>.09:
                return 6 if dy<0 else 9
    if width < .55*height:
        return 1

    # Opposing notches separate the open forms. Read their depths relative
    # to one another. Rounded ends can give shallow spurious notches.
    def notches(c):
        left = right = (0,0)
        if len(c)>3:
            hull = np.sort(cv2.convexHull(c,returnPoints=False),axis=0)
            dents = cv2.convexityDefects(c,hull)
            if dents is not None:
                x,y = local(c)
                for j,k,l,depth in dents[:,0]:
                    if abs(y[l])>.38*height:
                        continue
                    notch = depth/256,y[l]
                    if x[j]+x[k]<0:
                        left=max(left,notch)
                    else:
                        right=max(right,notch)
        return left,right

    (left,ly),(right,ry) = notches(outline)
    if max(left,right)<4.5:
        (left,ly),(right,ry) = notches(max(bright,key=cv2.contourArea))
    # A five has a vertical stroke above the waist on the left. A
    # three can have similar right-hand indentation but lacks this stroke.
    upper_left = np.any((x<-.38*width)&(y>0)&(y<.18*height))
    if upper_left and right>max(4,.65*left) and ry>0:
        return 5
    # A seven has a narrow stem and no foot. A two has a lower-right notch.
    if np.ptp(x[y<-.27*height]) < .72*width:
        return 7
    if ly>0 and ry<0 and right>2.5:
        return 2
    return 3 if left>3 else None


def stroke_candidates(im, mask):
    _,labels,stats,_ = cv2.connectedComponentsWithStats(np.uint8(mask))
    for i,(u,v,w,h,n) in enumerate(stats):
        if not i or not 95<n<650:
            continue
        m = labels[v:v+h,u:u+w]==i
        b = im[v:v+h,u:u+w].sum(2)
        peak = np.percentile(b[m],90)
        # Remove shaded vertical walls at two brightness levels.
        contours,bright = [
            cv2.findContours(np.uint8(m&(b>=cut*peak)),cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE)[0]
            for cut in (.70,.86)
        ]
        c = max(contours,key=cv2.contourArea)
        p = np.float32(xy(*(c[:,0]+[u,v]).T,.012)).T
        o,(w,h),a = cv2.minAreaRect(p)
        if w>h:
            w,h,a = h,w,a-90
        if not .035<h<.065 or w<.01:
            continue
        a *= pi/180
        t = np.array([[cos(a),-sin(a)],[sin(a),cos(a)]])
        x,y = ((p-o)@t).T
        d = stroke_digit(contours,bright,w,h,o,t,[u,v])
        if d is None:
            continue
        # Pinch across a slender stem below the crossbar.
        if d in (1,7):
            p = p[y<h*.16]
            if len(p)<4:
                continue
            dx,dy = np.linalg.eigh(np.cov(p.T))[1][:,0]
            a = (atan2(dy,dx)+pi/2)%pi-pi/2
            t = np.array([[cos(a),-sin(a)],[sin(a),cos(a)]])
            o = o-.004*t[:,1]
            x,y = ((p-o)@t).T
        span = x[abs(y)<.006]
        if len(span)>1 and np.ptp(span)>.006:
            yield d,*(o+t[:,0]*(span.max()+span.min())/2),.014,a,float(np.ptp(span))


def glyphs(im):
    hue, saturation, value = cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))
    # Recover saturated faces excluded by the shared wood hue filter.
    vivid = (saturation>110)&(value>200)
    extra = cv2.morphologyEx(np.uint8(vivid&(hue>=4)&(hue<=13)),cv2.MORPH_OPEN,None)
    mask = objects(im) | (extra>0)
    out = list(stroke_candidates(im,mask))
    if len(out)>=len(pads(im)):
        return out
    # Separate saturated glyphs touching a much paler pad or a shadow.
    saturated = saturation>110
    for candidate in stroke_candidates(im,mask&saturated):
        _,x,y,*_ = candidate
        if all(hypot(x-u,y-v)>.028 for _,u,v,*_ in out):
            out.append(candidate)
    return out

def nest_box(c,empty=False):
    q=cv2.approxPolyDP(c,3,True)[:,0]
    a,b=q,np.roll(q,-1,0)
    # Visible endpoints of the front bottom edge, paired with the far rim.
    dx,dy=(b-a).T
    front=np.argmax((a[:,1]+b[:,1])/2-.3*abs(dy)+.25*abs(dx))
    back=np.argmax(-dx-.7*abs(dy))
    P=np.array(xy(*np.stack([a[front],b[front]]).T)).T
    Q=np.array(xy(*np.stack([b[back],a[back]]).T)).T
    u,v=P[1]-P[0],Q[1]-Q[0]
    d=hypot(*u)
    if not .12<d<.32 or hypot(*v)<d: return
    t=u/d
    # Matching real lengths convert the apparent scale ratio to rim height.
    height=.543*(1-d/hypot(*v))
    if not .04<height<.17: return
    # Corners obscured by a flap shorten the fitted edge. Bound this noisy
    # scale estimate by the proportions of a shallow box.
    height=np.clip(height,.50*d,.58*d)
    # Once loaded, objects can obscure the front corners.
    if empty:
        # A single rounded corner can shorten the rear rim. A visible
        # vertical edge gives a second estimate from its ray displacement.
        # Prefer the higher rim when planning clearance.
        rays=np.array(xy(*a.T)).T+[0,.41]
        for foot in P+[0,.41]:
            z=.543*(1-(rays@foot)/(rays*rays).sum(1))
            err=np.linalg.norm(rays*(1-z[:,None]/.543)-foot,axis=1)
            plausible=(err<.006)&(z>.45*d)&(z<.58*d)
            if plausible.any():
                height=max(height,z[plausible].max())
    q=Q.mean(0)-(Q.mean(0)+[0,.41])*height/.543
    p=P.mean(0)
    depth=(q-p)@[-t[1],t[0]]
    if .08<depth<.3:
        return (p+q)/2,t,d,depth,height

def nest_balance(p,center,t,r,length,height,opening):
    # A bulky silhouette includes the tall near wall. Fit its long axis
    # across the body, giving the flared ends less weight. Remove the
    # variance of the viewing-ray offset through a vertical extrusion.
    points=p-(p+[0,.41])*(.5*height/.543)
    along=(points-center)@t
    weight=np.maximum(.25,1-(along/(.55*length))**2)
    cov=np.cov(points.T,aweights=weight)-np.outer(r,r)*height**2/12
    axis=np.linalg.eigh(cov)[1][:,1]
    if axis@t<0: axis=-axis
    if axis@t>.94: t=axis
    n=t[::-1]*[-1,1]
    # Balance about the projected mass but keep the pinch close enough
    # to the midpoint that a long load can still fit between both flaps.
    margin=np.clip(.25*(opening-length),0,.006)
    offset=np.clip(np.average(along,weights=weight),-margin,margin)
    band=abs((points-center)@t-offset)<.014
    if band.sum()<8: return center,t,.060
    low,high=np.percentile((points[band]-center)@n,[3,97])
    center=center+t*offset+n*(high+low)/2
    # The local body is usually lower than the tallest end.
    span=high-low-.75*height*abs(r@n)
    return center,t,np.clip(span,.048,.064)


def nest_item(im,c,opening=0):
    mask=cv2.drawContours(np.zeros(im.shape[:2],np.uint8),[c],0,1,-1)
    j,i=np.nonzero(mask)
    p=np.float32(xy(i,j)).T
    o,(w,h),a=cv2.minAreaRect(p)
    a=(a-90*(w<h))*pi/180
    t=np.array([cos(a),sin(a)])
    normal=t[::-1]*[-1,1]
    X=(p-o)@t
    core=abs(X)<.23*np.ptp(X)
    if core.sum()<10: return
    narrow=np.ptp(p[core]@normal)<.045
    if narrow:
        # A heavy head skews the rectangle. Fit the central handle instead.
        t=np.linalg.eigh(np.cov(p[core].T))[1][:,1]
        normal=t[::-1]*[-1,1]
    x,y=((p-o)@np.array([t,normal]).T).T
    length=np.ptp(x)
    if not .085<length<.26: return
    mid=(min(x)+max(x))/2
    x=x-mid
    # Compare shoulders, away from a pointed nose or rounded heel.
    ends=[(x*s>.19*length) for s in (-1,1)]
    cross=np.ptp(y[core])
    if min(b.sum() for b in ends)<5: return
    # Correct transverse extent and centroid for the visible near side.
    r=(o+np.array([0,.41]))/.543
    width=cross/(1+.70*abs(r@normal))
    height=width*(.95 if narrow else .75)
    center=o+t*mid+normal*(min(y[core])+max(y[core]))/2-r*height/2
    length-=height*abs(r@t)
    if not (.008<width<.084 and .07<length<.23): return
    if narrow:
        # Flared tools point toward the broad head, tapered ones toward
        # the thin tip. End width survives a chunky, dark handle.
        widths=[np.ptp(y[b]) for b in ends]
        if max(widths)>max(.039,1.55*cross):
            sign=1 if widths[1]>widths[0] else -1
        else:
            sign=1 if ends[1].sum()<ends[0].sum() else -1
    else:
        # Locate a heel cavity or rear window on the upper surface. The
        # visible wall would bias the sample to one side on oblique views.
        face=p-(p+[0,.41])*(.78*height/.543)-center
        u,v=(face@np.array([t,normal]).T).T
        light=im[j,i].mean(1)
        bands=[(abs(v)<.22*width)&(u*s>.16*length)&(u*s<.4*length) for s in (-1,1)]
        val=[light[b].mean() for b in (bands if all(b.any() for b in bands) else ends)]
        sign=1 if val[1]>val[0] else -1
    z=max(.014,.48*height)
    pinch=.89*width
    if pinch>.060:
        center,t,contact=nest_balance(p,center,t,r,length,height,opening)
        # Grip low on the supporting surface. Keep the full silhouette
        # width for the open approach, collision checks and slot spacing.
        z=.36*contact
        pinch=.89*contact
    angle=atan2(sign*t[1],sign*t[0])+pi/2
    return (*center,z,angle,pinch),width,length


def nest_scene(im):
    # Thin wooden shafts can disappear into the wood grain. Join the
    # smallest gaps first, stopping as soon as the set is complete.
    mask=objects(im).astype('uint8')
    result=None
    for radius in (0,2,4):
        fill=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,None,iterations=radius)
        contours=sorted(cv2.findContours(fill,0,2)[0],key=cv2.contourArea,reverse=True)
        if not contours: return
        box=nest_box(contours[0][:,0],empty=True)
        if box is None: continue
        items=[q for c in contours[1:] if cv2.contourArea(c)>=300 and (q:=nest_item(im,c,box[2]))]
        if items and (result is None or len(items)>len(result[1])):
            result=box,items
        if len(items)>=4: break
    return result


def nest_path(side,src,dst,width,high):
    # A half-turn of BOTH wrist poses preserves the directed object axis.
    best=None
    for turn in (0,pi):
        a=(*src[:3],src[3]+turn)
        b=(*dst[:3],dst[3]+turn)
        path=pick_path(side,a,b,.89*width,high,True)
        if path:
            rolls=np.array([q[5] for q,n in path])
            if np.max(abs(np.diff(rolls)))>pi: continue
            # A broad silhouette can include the entire visible side.
            # Limit the closed gap without reducing the open approach.
            for q,n in path:
                if q[6] < path[0][0][6]:
                    q[6]=min(q[6],jaw(src[4]))
            score=abs(rolls[0])+abs(rolls[-1])+sum(abs(np.diff(rolls)))
            if best is None or score<best[0]: best=score,path
    if best: return best[1]

def nest_clear(path,side,src,box):
    # Descend outside a nearby raised side flap, then move vertically
    # for the last few centimetres. Retrace this approach while lifting.
    center,t,length,depth,height=box
    x,y,_,a,_=src
    delta=src[:2]-center
    across=delta@t
    # Include the projection of the open fingers and the outward bow
    # of a joint-interpolated descent. The wrist can clear the flap
    # while its far pad hooks the corner.
    normal=t[::-1]*[-1,1]
    reach=.054*path[0][0][6]*abs(normal@[cos(a),sin(a)])
    if not length/2<abs(across)<length/2+.14 or abs(delta@normal)>depth/2+max(.065,reach+.050):
        return path
    # If the object lies near the front corner, skirt both edges. A
    # straight descent from park can drag the rear finger over the flap.
    shift=t*(1 if across>0 else -1)*(length/2+.15-abs(across))
    if delta@normal < -depth/3:
        shift-=normal*(depth/2+.11+delta@normal)
    raised,low,closed=path[:3]
    # At a front corner an open finger can sweep the flap before the
    # pads reach the object. Size the opening to the local cross section
    # and keep the wrist farther forward until the last descent.
    opening=raised[0][6]
    gap=-delta@normal-depth/2-reach
    side_gap=abs(across)-length/2-.055-.054*opening*abs(t@[cos(a),sin(a)])
    if delta@normal < -depth/2 and max(gap,side_gap)<.030 and src[4]>.035:
        # Two 7 mm pads plus 6 mm spare on each side.
        opening=min(opening,(src[4]/.89+.026)/.108)
        shift-=normal*reach
    for angle in (a,a+pi):
        high=ik(side,x+shift[0],y+shift[1],height+.125,angle,opening)
        near=ik(side,x,y,.053,angle,opening)
        if not high or not near or abs(near[5]-low[0][5])>.5: continue
        if abs(high[5]-near[5])<pi and abs(high[5]-path[4][0][5])<pi:
            grip=closed[0][-1]
            low=(low[0][:6]+[opening],low[1])
            # Keep wide grasps slow even on the detour.
            if raised[0][6]-grip>.30:
                closed=(closed[0],ceil(32*(raised[0][6]-grip)))
            descent=15 if opening<raised[0][6] else 10
            return [(high,12),(near,descent),low,closed,(near[:6]+[grip],6),
                    (high[:6]+[grip],12)]+path[4:]
    return path


def nest_relay(side,path,box,length,src,stage):
    # Handoffs run below the tops of the flaps. Even with safe endpoints
    # the base rotation can swing the load over a corner. Sample the
    # joint-space arc. Raise just the loaded traverse when the centre
    # or an end of the load passes near an outward-leaning flap.
    center,t,L,depth,height=box
    n=t[::-1]*[-1,1]
    up,out=path[-5][0],path[-4][0]
    for b,a,e,w,_,roll,_ in np.linspace(up,out,7)[1:-1]:
        r=.02-.264*cos(a)+.245*cos(e-a)-.056*sin(e-a)+.2417*cos(a-e-w)
        delta=[side*.3-r*sin(b),-.45+r*cos(b)]-center
        yaw=b-atan2(sin(roll)*sin(a-e-w),cos(roll))
        axis=np.array([sin(yaw),-cos(yaw)])
        points=delta+np.array([-.5,0,.5])[:,None]*length*axis
        dx=abs(points@t)-L/2-.055
        dy=abs(points@n)-depth/2
        if np.hypot(np.maximum(0,dx),np.maximum(0,dy)).min()>.045: continue
        high=ik(side,*src[:2],height+.16,0,up[6])
        over=ik(side,*stage[:2],height+.16,0,out[6])
        if high and over:
            high[5],over[5]=up[5],out[5]
            path[-4:-3]=[(high,12),(over,path[-4][1]),(out,12)]
        break
    return path


def nest_room(stage,width,length,others):
    # When bounding circles overlap, check the oriented footprints.
    # Include open fingers in the stage rectangle.
    def axes(a):
        return np.array([[sin(a),-cos(a)],[cos(a),sin(a)]])
    U=axes(stage[3])
    for pose,w,l in others:
        V=axes(pose[3])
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
    remaining=items.copy()
    for level,row in enumerate(layers):
        tools=all(w<.035 for _,w,_ in row)
        gap=(depth-sum(w for _,w,_ in row))/(len(row)+1)
        offset=depth/2-gap
        for index,(src,w,L) in enumerate(row):
            # Carry long items along the opening. Put the first load
            # down on the empty floor, leaving space for the open pads.
            final=atan2(t[1],t[0])-pi/2
            lane=offset-w/2
            offset-=w+gap
            release=height+(.031 if .89*w>.060 else .022)
            if L+.009<length:
                if not level and not index and .04<w<.067:
                    room=depth/2-(w+.024)/2-.012
                    if room>.018:
                        lane=np.clip(lane,-room,room)
                        release=.060
                elif level and tools and abs(lane)+w/2+.025<depth/2:
                    # A light handle can turn crosswise when it bounces
                    # off the previous layer. Guide it just below the rim.
                    release=height-.012
            slot=center+t[::-1]*[-1,1]*lane
            dst=(*slot,release,final)
            # Clear the two raised side flaps before turning over the opening.
            high=height+.148
            path=nest_path(receiver,src,dst,w,high)
            if path and cost(receiver,src)<.495:
                yield receiver,path,(src,dst,w,L,high,False)
                remaining.remove((src,w,L))
                continue
            # On a long crossing, set down in free space within both arms' reach.
            donor=-receiver
            best=None
            others=[item for item in remaining if item[0]!=src]
            for x in (-.12,-.07,0,.07,.12):
                for y in np.linspace(-.24,-.32,5):
                    room=min([.16,hypot(x-center[0],y-center[1])-.14]+
                             [hypot(x-a[0],y-a[1])-.5*l for a,_,l in others])
                    tight=room<L/2+.008
                    if tight and (room<.02 or hypot(x-center[0],y-center[1])<.14+L/2+.008):
                        continue
                    for k in (0,1,-1,2):
                        stage=(x,y,src[2],final+k*pi/2,src[4])
                        if tight and not nest_room(stage,w,L,others): continue
                        first=nest_path(donor,src,stage,w,.14)
                        second=nest_path(receiver,stage,dst,w,high)
                        if first and second:
                            score=(not tight,room-.025*abs(k)-max(0,abs(x)-.07))
                            if best is None or score>best[0]:
                                best=score,first,stage,second
            if best:
                _,first,stage,second=best
                leg=nest_clear(nest_carry(first,src,stage,w),donor,src,box)
                if .89*w>.060:
                    leg=nest_pinch(leg,donor,src,w,L)
                yield donor,nest_relay(donor,leg,box,L,src,stage),None
                yield receiver,second,(stage,dst,w,L,high,True)
            elif path:
                yield receiver,path,(src,dst,w,L,high,False)
            if best or path: remaining.remove((src,w,L))

def nest_carry(path, src, dst, width):
    # Derive traverse time from physical distance even when the pinched gap
    # is smaller than the item. Keep the shared tall-item lift and descent.
    duration = ceil(84*hypot(src[0]-dst[0], src[1]-dst[1]))
    minimum = {4: duration}
    if width > .055:
        minimum.update({2: 9, 3: 14, 5: 12})  # close, raise, lower
    return [(q, max(n, minimum.get(i, 0))) for i, (q, n) in enumerate(path)]


def nest_receive(im, stage, width, length, retry=False, contours=None):
    # A sliding item can leave the original pinch entirely. Match nearby
    # silhouettes to both object dimensions before moving the contact.
    best = None
    if contours is None:
        contours = (c for _, _, c in pieces(im, 150))
    for contour in contours:
        item = nest_item(im, contour)
        if item is None:
            continue
        pose, w, span = item
        distance = hypot(stage[0]-pose[0], stage[1]-pose[1])
        if distance > length/2 + width or not (.6 < w/width < 1.5 and .6 < span/length < 1.4):
            continue
        delta = (pose[3]-stage[3]+pi/2)%pi-pi/2
        # A retry needs stronger evidence than reacquiring a sliding item.
        # A dropped tool can spin end for end and slide beyond the
        # original pinch. Require a close shape match and trust its
        # newly visible direction before retrying.
        spun=(retry and width<.035 and .28*length<distance<.5*length and
              abs(span/length-1)<.10 and abs(w/width-1)<.15 and
              cos(pose[3]-stage[3])<-.90)
        if spun:
            delta=pose[3]-stage[3]
        elif retry and (distance > .28*length or abs(delta) > .55):
            continue
        score = distance + abs(span-length) + 2*abs(width-w)
        if best is None or score < best[0]:
            # The handoff supplies the front direction. The outline supplies
            # only a rotation modulo a half turn.
            pinch = min(stage[4],pose[4]) if retry else stage[4]
            # A side view of a tall object can exaggerate its width.
            # If the parked view exposes a narrower section, carry
            # that lower contact and tighter closure into the second leg.
            z=stage[2]
            if not retry and width>.055 and w>.055 and pose[4]<pinch-.003:
                pinch=pose[4]
                z=min(z,pose[2])
            best = score, (*pose[:2], z, stage[3]+delta, pinch), w
    if best:
        return best[1:]


def nest_miss(im,stage,width,length,box):
    match=nest_receive(im,stage,width,length,True)
    if match or width>.035: return match
    # A tool can roll until its upper end touches the front wall in
    # projection. Cut the wall away on the table plane and check the
    # remaining outline against the original pickup pose and dimensions.
    center,t,L,depth,_=box
    n=t[::-1]*[-1,1]
    delta=stage[:2]-center
    if delta@n>-depth/2-.035 or abs(delta@t)>L/2+length: return
    mask=objects(im).astype('uint8')
    j,i=np.nonzero(mask)
    p=np.array(xy(i,j)).T-center
    cut=p@n>-depth/2-.018
    mask[j[cut],i[cut]]=0
    contours=(c for c in cv2.findContours(mask,0,2)[0] if cv2.contourArea(c)>=150)
    return nest_receive(im,stage,width,length,True,contours)


def nest_entry(side,path,src,dst,box,width):
    # Swing into alignment in front of the opening, then cross the low lip.
    # This avoids dragging the heel of a long item over an upright side flap.
    center,t,_,depth,height=box
    front=center-t[::-1]*[-1,1]*(depth/2+.10)
    out=path[-4][0]
    pitch=out[3]-out[1]+out[2]+pi/2
    yaw=out[0]-atan2(sin(out[5])*cos(pitch),cos(out[5]))
    via=ik(side,*front,height+.14,yaw,out[-1])
    if via:
        # Avoid an extra half-turn en route. Only the release pose must
        # finish the object's rotation.
        lo,hi=sorted((path[-5][0][5],out[5]))
        via[5]=min(hi,max(lo,via[5]))
        inbound=max(12,ceil(90*hypot(*(front-src[:2]))))
        cross=max(14,ceil(90*hypot(*(front-dst[:2]))))
        route=[(via,inbound),(out,cross)]
        # A heavy load can swing into the side flap on a diagonal carry.
        # Round the front corner before travelling along the low wall.
        delta=src[:2]-center
        across=delta@t
        if out[6]>jaw(.035) and abs(across)>box[2]/2+.09 and delta@(-t[1],t[0])>-depth/2:
            corner=front+t*np.sign(across)*(box[2]/2+.13)
            bend=ik(side,*corner,height+.145,yaw,out[-1])
            if bend:
                bend[5]=.5*(path[-5][0][5]+via[5])
                route=[(bend,max(15,ceil(100*hypot(*(corner-src[:2]))))),(via,22),(out,cross)]
        path[-4:-3]=route
    if dst[2]<height:
        # Stop above the opening so the last descent is nearly vertical.
        # Hold the pose on both sides of the release before withdrawing.
        closed,opened,retreat=path[-3:]
        lip=ik(side,*dst[:2],height+.015,yaw,out[-1])
        if lip and abs(lip[5]-out[5])<pi and abs(lip[5]-closed[0][5])<pi:
            gap=min(opened[0][-1],(width+.024)/.108)
            freed=opened[0][:6]+[gap]
            path[-3:]=[(lip,11),closed,(closed[0],4),(freed,7),(freed,3),
                       (lip[:6]+[gap],10),retreat]
    return path


def nest_watch(im,box):
    # Retain the dimensions and update only a credible rigid displacement.
    # The route iterator shares these two vectors with the image loop.
    center,t,length,depth,height=box
    for _,_,c in pieces(im,4000):
        other=nest_box(c)
        if other is None: continue
        p,v,l,d,h=other
        shift=hypot(*(p-center))
        if abs(length-l)<.018 and abs(depth-d)<.028 and shift<.12 and t@v>.78:
            if shift>.009 or t@v<.998:
                center[:]=p
                t[:]=v
            return


def nest_pinch(path,side,src,width,length,retry=False,handoff=False):
    # Joint interpolation bows outwards even for a vertical move. Check
    # the last part of descent against the jaw clearance and handle length.
    if len(path)!=8: return path  # a flap detour already has a low waypoint
    up,low,closed,lift=path[:4]
    q=low[0]
    _,a,b,c=(np.array(q)+.15*(np.array(up[0])-q))[:4]
    radius=.02-.264*cos(a)+.245*cos(b-a)-.056*sin(b-a)+.2417*cos(a-b-c)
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
            closing=max(8,ceil(32*(q[6]-closed[0][6])))
            return [up,(near,9),(q,7),(closed[0],closing),(closed[0],2),
                    (near[:6]+[closed[0][6]],7),lift]+path[4:]
    return path


def nest_handle(im,src,width,length):
    # Estimate the balance point from the material along a handle.
    # Sample the central plane, then approximate section area by the
    # square of the visible width. Keep the pinch on the shaft.
    j,i=np.nonzero(objects(im))
    p=np.array(xy(i,j,.45*width)).T-src[:2]
    a=src[3]
    axis=np.array([sin(a),-cos(a)])
    normal=np.array([cos(a),sin(a)])
    x,y=p@axis,p@normal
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
    return (*center,src[2],a,src[4]-.003),shift


def nest_head(im,pose,width,length,box,offset,side):
    # A thin handle may sit below the pads. On a confirmed miss look
    # for a crosspiece with opposed contacts near its broad end.
    a=pose[3]
    axis=np.array([sin(a),-cos(a)])
    normal=np.array([cos(a),sin(a)])
    j,i=np.nonzero(objects(im))
    p=np.array(xy(i,j,.010)).T-pose[:2]
    u,v=p@axis,p@normal
    end=(u>.31*length)&(u<.56*length)&(abs(v)<.040)
    u,v=u[end],v[end]
    if len(v)<20: return
    lo,hi=np.percentile(v,[1,99])
    span=hi-lo
    if min(hi,-lo)<max(width,.017) or span>.071: return
    left,right=u[v<lo*.65],u[v>hi*.65]
    if min(len(left),len(right))<4: return
    left,right=np.median(left),np.median(right)
    if abs(left-right)>.013: return
    shift,across=(left+right)/2,(hi+lo)/2
    point=pose[:2]+shift*axis+across*normal

    # Check space for the open fingers at pickup. Map both offsets into
    # the box frame so the handle still lands along the assigned lane.
    center,t,L,depth,height=box
    n=t[::-1]*[-1,1]
    delta=point-center
    reach=.054*min(1,jaw(.89*span)+.24)
    if max(abs(delta@t)-L/2,abs(delta@n)-depth/2)<reach+.010: return
    room=depth/2-span/2-.012
    if room<0 or shift>L/2-.016: return
    slot=center-t*shift+n*np.clip(offset-across,-room,room)
    src=(*point,.014,a,.89*span)
    dst=(*slot,height+.022,atan2(t[1],t[0])-pi/2)
    path=nest_path(side,src,dst,span,height+.148)
    if path: return path,src,dst,span


def nest_steady(path):
    # Limit yaw acceleration on long wrist turns while the pads hold
    # the tool. Keep the low grasp still until the jaws have settled.
    grip=min(q[6] for q,_ in path)
    for i in range(1,len(path)):
        a=path[i-1][0]
        b,n=path[i]
        if a[6]==b[6]==grip:
            turn=abs((b[0]-b[5])-(a[0]-a[5]))
            reach=max(abs(b[k]-a[k]) for k in (1,2,3))
            path[i]=(b,max(n,ceil(17*turn),ceil(15*reach)))
    return path


def pack(m,im):
    scene=nest_scene(im)
    if scene is None: return
    box,items=scene
    spent=24  # initial and final parks, all transfers start and end clear
    missed=[]

    def commands(side,path):
        for q,n in path:
            m.go({side:q},n)
        return m.park()

    for side,path,delivery in nest_routes(items,box):
        if delivery:
            src,dst,w,length,high,handoff=delivery
            if handoff:
                measured=nest_receive(im,src,w,length)
                if measured:
                    adjusted=nest_path(side,measured[0],dst,w,high)
                    if adjusted:
                        path,src=adjusted,measured[0]
            # Balance direct pickups with a large turn or a lever arm
            # longer than the handle is wide.
            # Match the same off-centre grasp at the destination.
            pickup=src
            balanced=False
            if not handoff and w<.035:
                match=nest_handle(im,src,w,length)
                if match and (abs(match[1])>w or cos(src[3]-dst[3])<-.7):
                    pose,shift=match
                    target=(*(dst[:2]-shift*box[1]),*dst[2:])
                    adjusted=nest_path(side,pose,target,w,high)
                    if adjusted:
                        path,src,dst=adjusted,pose,target
                        balanced=True
            path=nest_carry(path,src,dst,w)
            opening=path[0][0][6]
            if not handoff:
                path=nest_clear(path,side,src,box)
            path=nest_pinch(path,side,src,w,length,retry=balanced,handoff=handoff)
            path=nest_entry(side,path,src,dst,box,w)
            # A longer detour or a loose handoff needs a gentler turn.
            if balanced or path[0][0][6]<opening or (handoff and w>.055 and src[4]<delivery[0][4]-.003):
                nest_steady(path)
            offset=(dst[:2]-box[0])@(-box[1][1],box[1][0])
        rows=commands(side,path)
        spent+=len(rows)
        if spent>1300: return
        im=yield rows
        if delivery:
            nest_watch(im,box)
            if nest_miss(im,pickup,w,length,box):
                missed.append((side,pickup,w,length,offset))

    # Give every item a first attempt before spending spare time on a
    # second grasp. Confirm the same free silhouette at the pickup site.
    for side,src,w,length,offset in missed:
        match=nest_miss(im,src,w,length,box)
        if not match: continue
        pose,width=match
        center,t,L,depth,height=box
        delta=pose[:2]-center
        normal=t[::-1]*[-1,1]
        if abs(delta@t)<L/2+.05 and abs(delta@normal)<depth/2+.04: continue
        head=nest_head(im,pose,width,length,box,offset,side) if width<.035 else None
        if head:
            path,pose,dst,width=head
        else:
            # Try a fresh patch on a narrow handle, carrying that same
            # offset to the release. Lower the grasp on a rolled item.
            shift=.10*length if width<.035 else 0
            x,y,z,a,pinch=pose
            # A projected handle includes the visible side. On a confirmed
            # miss take up extra slack, keeping the approach gap unchanged.
            if width<.035: pinch-=.005
            pose=(x+shift*sin(a),y-shift*cos(a),max(.014,z-.004),a,pinch)
            release=height+(.031 if .89*min(w,width)>.060 else .022)
            dst=(*(center+normal*offset-t*shift),release,atan2(t[1],t[0])-pi/2)
            path=nest_path(side,pose,dst,min(w,width),height+.148)
        if not path: continue
        path=nest_clear(nest_carry(path,pose,dst,width),side,pose,box)
        if head and len(path)>8:
            # The flap detour already slows the approach. Wait for the
            # pads to settle before lifting the long lever by one end.
            path.insert(4,(path[3][0],2))
        path=nest_pinch(path,side,pose,width,length,True)
        path=nest_entry(side,path,pose,dst,box,width)
        if head: nest_steady(path)
        rows=commands(side,path)
        if spent+len(rows)<=1300:
            spent+=len(rows)
            im=yield rows
            nest_watch(im,box)

def sweep_tools(im):
    # Both tools widen from a thin shaft. Orient their long axes by
    # comparing transverse spans near the two ends.
    pan=brush=None
    for _,_,c in pieces(im,500):
        p=np.float32(xy(*c.T,.015)).T
        _,(w,h),a=cv2.minAreaRect(p)
        if not .19<max(w,h)<.36: continue
        a=a*pi/180+(h>w)*pi/2
        d=np.array([cos(a),sin(a)])
        t=np.array([-d[1],d[0]])
        x,y=p@d,p@t
        if np.ptp(y[x<x.min()+.07])>np.ptp(y[x>x.max()-.07]):
            d,t=-d,-t
        poly=cv2.approxPolyDP(c,2.5,True)[:,0]
        if .14<min(w,h)<.26:
            # The long straight lip lies on the table. The handle is
            # elevated, so project its silhouette at rim height.
            edge=np.array(xy(*poly.T)).T
            j=np.linalg.norm(edge-np.roll(edge,1,axis=0),axis=1).argmax()
            lip=(edge[j]+edge[j-1])/2
            dx,dy=edge[j]-edge[j-1]
            axis=np.array([-dy,dx])/hypot(dx,dy)
            if axis@d<0: axis=-axis
            q=np.array(xy(*c.T,.038)).T
            r=(lip-q)@axis
            if .22<r.max()<.34:
                shaft=q[(r.max()-r>.02)&(r.max()-r<.09)]
                if len(shaft)<2: continue
                cross=np.array([-axis[1],axis[0]])
                lateral=(shaft-lip)@cross
                grip=lip-(r.max()-.06)*axis+cross*(lateral.max()+lateral.min())/2
                # A far handle can be grasped nearer its neck to avoid
                # tilting the wrist at first contact.
                grip+=np.clip(cost(-1,grip)-.5,0,.034)*axis
                pan=grip,atan2(axis[1],axis[0]),lip-grip
        elif .045<min(w,h)<.13:
            x=p@d-(p@d).min()
            shaft=p[(x>.022)&(x<.113)]@t
            if len(shaft)<2: continue
            grip=d*((p@d).min()+.073)+t*(shaft.min()+shaft.max())/2
            # The working face is the far edge on the protruding side.
            q=np.array(xy(*poly.T,.015)).T
            y=(q-grip)@t
            if -y.min()>y.max(): t=-t
            score=(q-grip)@t
            j=(np.minimum(score,np.roll(score,1))+
               .5*abs((q-np.roll(q,1,axis=0))@d)).argmax()
            face=(q[j]+q[j-1])/2
            edge=q[j]-q[j-1]
            if edge@np.array([t[1],-t[0]])<0: edge=-edge
            span=hypot(*edge)
            if .055<span<.14:
                brush=grip,atan2(d[1],d[0]),face-grip,atan2(edge[1],edge[0]),span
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
    advance=.018*np.array([cos(yaw),sin(yaw)])
    return p+advance,yaw,off-advance,edge


def scoop_lane(pan,brush,blocks,setback=0):
    # Plan along the lip normal, grouping close transverse coordinates.
    # Near lanes first, keeping the handle over previously cleared space.
    best=float('inf')
    result=None
    for a in np.linspace(-.36,.6,25):
        d=np.array([cos(a),sin(a)])
        t=np.array([-d[1],d[0]])
        x,y=blocks@d,blocks@t
        mid=(y.max()+y.min())/2
        lip=(x.min()-.058-setback)*d+mid*t
        hold=lip-broom_turn(pan[2],a-pan[1])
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
                center=(lane.max()+lane.min())/2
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
    p=lip+x[:,None,None]*d+y[:,None]*[-d[1],d[0]]
    u,v=uv(*p.transpose(2,0,1))
    seen=objects(im)[v.astype(int).clip(0,479),u.astype(int).clip(0,639)]
    stop=np.argmax(~seen,axis=0)
    edge=x[stop[stop>4]]
    if len(edge)<12: return
    shift=float(np.median(edge))
    if not bearing: return shift
    slope=np.polyfit(y[stop>4],edge,1)[0]
    return shift,atan2(-slope,1)


def scoop_path(side,points):
    # Each pose specifies the shaft bearing and its downward pitch.
    # Retain one continuous wrist branch even when the bearing crosses pi.
    path=[]
    for p,z,a,g,n,b in points:
        if b:
            t=[-sin(b)*cos(a),-sin(b)*sin(a),-cos(b)]
            q=orient(side,(*p,z),t,[sin(a),-cos(a),0],g)
            if not q: q=orient(side,(*p,z),t,[-sin(a),cos(a),0],g)
        else:
            q=ik(side,*p,z,a+pi/2,g) or ik(side,*p,z,a-pi/2,g)
        if q is None: return
        q[5]+=pi*round((q[0]-a-pi/2-q[5])/pi)
        path.append((q,n))
    rolls=[q[5] for q,n in path]
    shift=pi*round((max(rolls)+min(rolls))/(2*pi))
    for q,n in path:
        q[5]-=shift
        if abs(q[5])>3.14: return
    return path


def scoop_handoff(m,pan,brush):
    p,w,off,edge=brush
    stage=np.array([.055,-.333])
    yaw=w+(.10-edge+pi)%(2*pi)-pi
    g=jaw(.019)
    # If the head starts beside the pan handle, slide away before lifting.
    # First retract toward the base, then clear the rim and blocks from above.
    avoid=[]
    if cost(-1,p)>.497:
        # Reach the handle nearer its butt, then draw it into the
        # vertical workspace on the table before trying to lift.
        p=p-.040*np.array([cos(w),sin(w)])
        base=np.array([-.3,-.45])
        p0=base+.425*(p-base)/cost(-1,p)
        avoid=[(p0,.017,w,g,19,0)]
    elif hypot(*(pan[0]-p-off))<.19:
        delta=p-pan[0]
        p0=p+.075*delta/max(.001,hypot(*delta))
        avoid=[(p0,.017,w,g,18,0)]
    else: p0=p
    for h in (.143,.10,.073,.048):
        if not ik(-1,*p0,h,tilt=0): continue
        first=[(p,h,w,.62,24,0),(p,.016,w,.62,14,0),(p,.016,w,g,11,0)]
        lift=p0+.38*(np.array([-.25,-.25])-p0)
        carry=[(p0,h,w,g,17,0),(lift,.155,w,g,23,0),
               (stage,.155,yaw,g,48,0),(stage,.017,yaw,g,23,0),
               (stage,.017,yaw,.62,10,0),(stage,.103,yaw,.62,14,0)]
        path=scoop_path(-1,first+avoid+carry)
        if path:
            for q,n in path: m.go({-1:q},n)
            return True


def dust_shaft(im,pan):
    # Estimate the pan's narrow straight shaft from transverse sections
    # at its measured elevation. Reject the hole and the flared ends.
    p,a,off=pan
    axis=np.array([cos(a),sin(a)])
    cross=np.array([-axis[1],axis[0]])
    mouth=p+off
    x=np.linspace(-.259,-.188,49)
    y=np.arange(-.05,.051,.001)
    grid=mouth+x[:,None,None]*axis+y[:,None]*cross
    u,v=uv(*grid.transpose(2,0,1),.033)
    mask=objects(im)[np.rint(v).astype(int).clip(0,479),np.rint(u).astype(int).clip(0,639)]
    low=np.where(mask,y,np.inf).min(1)
    high=np.where(mask,y,-np.inf).max(1)
    valid=(high-low>.024)&(high-low<.044)
    return x[valid],(high[valid]+low[valid])/2,high[valid]-low[valid]


def lip_shaft(im,pan,retry=False):
    p,a,off=pan
    axis=np.array([cos(a),sin(a)])
    cross=np.array([-axis[1],axis[0]])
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


def scoop_pick(tool,z,opened=.62,hover=.108):
    p,w=tool[:2]
    g=jaw(.019)
    return [(p,hover,w,opened,26,0),(p,z,w,opened,15,0),
            (p,z,w,g,11,0),(p,hover,w,g,18,0)]


def dust_pick(pan):
    # Near full extension a long joint-space descent bows sideways
    # across the shaft. Shorten the final descent and initial lift.
    hover=.068 if cost(-1,pan[0])>.46 else .108
    return scoop_pick(pan,*pan[3:],hover)


def scoop_plan(pan,brush,route,correction=0,steer=True):
    lip,a,strokes,yaw=route
    d=np.array([cos(a),sin(a)])
    g=jaw(.019)
    # Positive pitch tips the pan forward. Raise the handle less than
    # the rigid lever drop so that the leading edge bears on the table.
    offset=broom_turn(pan[2],a-pan[1])
    pitch=.071
    hold=lip-offset+(1-cos(pitch))*(offset@d)*d
    z=pan[3]+sin(pitch)*(offset@d)-.004
    left=dust_pick(pan)+[(hold,.108,a,g,39,0),(hold,z,a,g,19,pitch)]
    right=scoop_pick(brush,.016)+[(strokes[0][0],.108,yaw,g,39,0),
                                   (strokes[0][0],.016,yaw,g,19,0)]
    reach=brush[2]@[cos(brush[1]),sin(brush[1])]
    # Two separated lanes can leave cubes at opposite corners. Turn
    # the edge normal inward while still on the table, keeping the
    # bristle centre on its original line. Straighten at the ramp.
    cross=np.array([-d[1],d[0]])
    head=broom_turn(brush[2],yaw-brush[1])
    lanes=[(start+head-lip)@cross for start,_,_ in strokes]
    wide=steer and len(lanes)==2 and lanes[0]<-.055 and lanes[1]>.055
    slide=0
    for i,(start,end,_) in enumerate(strokes):
        if i:
            right.extend([(start,.108,yaw,g,37,0),(start,.016,yaw,g,18,0)])
            left.extend([(hold+slide*d,z,a,g,1,pitch)]*2)
        # Advance under the blocks without pulling the pan back between
        # passes. Stop short of the nearest block in a subsequent lane.
        limit=min([.064]+[dist-.026 for _,_,dist in strokes[i+1:]])
        stop=end+(limit+correction-.097)*d
        angle=np.clip(atan2(lanes[i],(start-stop)@d),-.21,.21) if wide else 0
        for u in np.linspace(0,1,71)[1:]:
            f=u*u*(3-2*u)
            point=start+f*(stop-start)
            # Raise the handle over the sidewall as the tip enters the pan.
            close=np.clip(1-((point-stop)@d)/.113,0,1)
            tilt=.24*close
            turn=0
            if wide:
                turn=angle*min(1,(start-point)@d/.052)*(1-close)
                point=point+head-broom_turn(head,turn)
            right.append((point,.016+.006*close+reach*sin(tilt),yaw+turn,g,1,tilt))
            left.append((hold+(slide+(limit-slide)*close)*d,z,a,g,1,pitch))
        slide=limit
        right.extend([(stop,right[-1][1],yaw,g,6,.24),(stop,.108,yaw,g,19,0)])
        left.extend([(hold+slide*d,z,a,g,1,pitch)]*2)
    # Release only after the brush clears the mouth. Keep the tray still
    # until the blocks settle instead of dragging it out from under them.
    start=strokes[-1][0]
    right.extend([(start,.108,yaw,g,36,0),(start,.017,yaw,g,18,0),
                  (start,.017,yaw,.62,9,0),(start,.108,yaw,.62,15,0)])
    finish=lip-offset+slide*d
    left.extend([(finish,pan[3],a,g,15,0),(finish,pan[3],a,g,1,0),
                 (finish,pan[3],a,.62,9,0),(finish,.108,a,.62,15,0)])
    path=scoop_path(1,right)
    # Motion inserts extra rows for joint steps above 0.1 radians.
    # Keep the original sweep if steering would stretch a stroke.
    if wide and (not path or any(n==1 and np.max(abs(np.subtract(q[:6],prev[:6])))>.1
                                for (prev,_),(q,n) in zip(path,path[1:]))):
        return scoop_plan(pan,brush,route,correction,False)
    return scoop_path(-1,left),path


def finish_blocks(im):
    # The most distant cubes sometimes fall just below the shared
    # contour-area cutoff. Apply the same footprint test to those too.
    blocks=[p[:2] for p in cubes(im) if p[2]<.032]
    for u,v,c in pieces(im,66):
        if cv2.contourArea(c)>=90: continue
        p=np.array(xy(*c.T))
        mid=(p.min(1)+p.max(1))/2
        w=np.ptp(p,1)/(1+abs(mid+[0,.41])/.543)
        if .018<w.min() and w.max()<min(.031,w.min()*1.25):
            blocks.append(xy(u,v,.011))
    return np.array(blocks)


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
    t=np.array([-d[1],d[0]])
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
    p=lip+x[:,None,None]*d+y[:,None]*t
    u,v=uv(*p.transpose(2,0,1),.012)
    rgb=im[np.rint(v).astype(int).clip(0,479),np.rint(u).astype(int).clip(0,639)]
    h,s,v=cv2.split(cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV))
    mask=(v>120)&((h<4)|(h>34)|((h>15)&(s>165))|((v>205)&(s<36)))
    count,labels,stats,_=cv2.connectedComponentsWithStats(mask.astype('uint8'))
    seen=[]
    for label in range(1,count):
        if not 27<=stats[label,-1]<730: continue
        i,j=np.where(labels==label)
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


def finish_push(pan,brush,route,target,slide):
    # Come down outside the cluster. Keep the bristles low as the tray
    # advances, then drive inward and up the ramp with the handle raised.
    lip,a,strokes,yaw=route
    edge,far,center=target
    d=np.array([cos(a),sin(a)])
    t=np.array([-d[1],d[0]])
    offset=broom_turn(pan[2],a-pan[1])
    pitch=.071
    hold=lip-offset+((1-cos(pitch))*(offset@d)+slide)*d
    z=pan[3]+sin(pitch)*(offset@d)-.004
    g=jaw(.019)
    advance=.037 if cost(-1,hold+.037*d)<.458 else 0
    # When only a corner remains loaded, put the outer bristles beyond
    # it and angle their normal inward. Advance under the brush even if
    # a full step would stretch the left arm too far.
    corner=abs(center)>.047 and far<.04
    bearing=yaw
    # The near scan ends at 132 mm. More distant squares need a
    # diagonal return path with the bristles normal to the stroke.
    wide=far>.14
    if wide: yaw+=np.clip(atan2(center,far+.06),-.48,.48)
    if corner:
        yaw+=.24*np.sign(center)
        if not advance and cost(-1,hold+.022*d)<.458: advance=.022
    head=broom_turn(brush[2],yaw-brush[1])
    reach=brush[2]@[cos(brush[1]),sin(brush[1])]
    lateral=np.clip(center,-.057,.057)
    if wide: lateral=center+.061*np.tan(yaw-bearing)
    if corner: lateral=np.clip(center*1.15,-.078,.078)
    start=edge+(far+.061)*d+lateral*t-head
    # Bound penetration even if the pan slips or the scan sees a block.
    depth=min(.108,.118+(edge-lip)@d-slide)
    inward=np.clip(center*.55,-.027,.027)
    if wide: inward=0
    if corner: inward=np.clip(center*.65,-.037,.037)
    stop=edge+(advance-depth)*d+inward*t-head
    rest=strokes[-1][0]
    right=[(start,.108,yaw,g,25,0),(start,.015,yaw,g,15,0)]
    left=[(hold,z,a,g,1,pitch)]*2
    for u in np.linspace(0,1,58 if wide else 42)[1:]:
        f=u*u*(3-2*u)
        p=start+f*(stop-start)
        load=np.clip(1-((p-stop)@d)/.125,0,1)
        tilt=.17*load
        right.append((p,.015+.003*load+reach*sin(tilt),yaw,g,1,tilt))
        left.append((hold+advance*load*d,z,a,g,1,pitch))
    right.extend([(stop,right[-1][1],yaw,g,6,.17),(stop,.108,yaw,g,14,0),
                  (rest,.108,bearing,g,24,0)])
    left.extend([(hold+advance*d,z,a,g,1,pitch)]*3)
    finish=lip-offset+(slide+advance)*d
    left.extend([(finish,pan[3],a,g,15,0),(finish,pan[3],a,.62,9,0),
                 (finish,.108,a,.62,15,0)])
    right.extend([(rest,.017,bearing,g,18,0),(rest,.017,bearing,.62,9,0),
                  (rest,.108,bearing,.62,15,0)])
    return scoop_path(-1,left),scoop_path(1,right),advance


def retain_gap(brush,route,slide):
    # The pan has moved since the last sweep started. The original
    # starting position can now put the brush down on top of the lip.
    lip,a,strokes,yaw=route
    d=np.array([cos(a),sin(a)])
    rest=strokes[-1][0]
    face=rest+broom_turn(brush[2],yaw-brush[1])
    return (face-lip)@d-slide


def retain_park(m,brush,route,slide,right,used):
    gap=retain_gap(brush,route,slide)
    if gap>=.105: return [],right
    _,a,strokes,yaw=route
    p=strokes[-1][0]+(.138-gap)*np.array([cos(a),sin(a)])
    g=jaw(.019)
    path=scoop_path(1,[(p,.108,yaw,g,14,0),(p,.017,yaw,g,18,0),
                       (p,.017,yaw,.62,9,0),(p,.108,yaw,.62,15,0)])
    if not path: return [],right
    shift=pi*round((m.q[1,5]-path[0][0][5])/pi)
    for q,n in path:
        q[5]+=shift
        if abs(q[5])>3.14: return [],right
    # Keep both hands closed and the brush high until safely outboard.
    trial=Motion()
    trial.q=m.q.copy()
    trial.go({1:path[0][0]},14)
    if used+len(trial.moves)+42>950: return [],right
    m.q=trial.q
    return trial.take(),path


def tray_settle(m,pan,route,slide,right,used,advance):
    # Slide the lip under a shallow load with the same pitch as the
    # sweep. Level onto the table without swinging the mouth back up.
    lip,a=route[:2]
    d=np.array([cos(a),sin(a)])
    offset=broom_turn(pan[2],a-pan[1])
    p=lip-offset+(slide+advance)*d
    z=pan[3]
    under=(p,z+sin(.071)*(offset@d)-.004,a,jaw(.019),18,.071)
    path=scoop_path(-1,[under,(p,z,a,jaw(.019),12,0),
                         (p,z,a,.62,9,0),(p,.108,a,.62,15,0)])
    if not path: return
    shift=pi*round((m.q[0,5]-path[0][0][5])/pi)
    for q,n in path:
        q[5]+=shift
        if abs(q[5])>3.14: return
    trial=Motion()
    trial.q=m.q.copy()
    trial.go({-1:path[0][0],1:right[-3][0]},path[0][1])
    trial.go({-1:path[1][0]},path[1][1])
    for (l,n),(r,k) in zip(path[-2:],right[-2:]):
        trial.go({-1:l,1:r},max(n,k))
    rows=trial.take()
    last=trial.q
    # Include the initial 12 commands and the actual final park length.
    if 12+used+len(rows)+len(trial.park(True))<=1000:
        m.q=last
        return rows


def dust_check(im,source,lip,d):
    # Return a destination shift, a retry displacement or neither.
    # Verify the orientation too. A stationary oblique lip crossing
    # the desired opening can have a deceptively small median error.
    origin=source[0]+source[2]
    normal=np.array([cos(source[1]),sin(source[1])])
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
    if pan is None or brush is None or not len(blocks): return
    if not scoop_handoff(m,pan,scoop_brush(brush)): return
    rows=m.park()
    used=len(rows)
    im=yield rows
    for attempt in range(4):
        pan,brush=sweep_tools(im)
        if pan and brush and cost(1,brush[0])<.45 and .11<hypot(*brush[2])<.19: break
        if attempt==3: return
        m.go({},10)
        used+=10
        im=yield m.take()
    updated=finish_blocks(im)
    if len(updated)==len(blocks): blocks=updated
    span=brush[4]
    brush=scoop_brush(brush)
    source=pan
    survey=im
    pan=lip_shaft(survey,source)
    route=scoop_lane(pan,brush,blocks)
    if not route: return
    left,right=scoop_plan(pan,brush,route)
    if not left or not right: return
    for (l,n),(r,k) in zip(left[:6],right[:6]):
        m.go({-1:l,1:r},max(n,k))
    used+=len(m.moves)
    im=yield m.take()
    lip,a=route[:2]
    d=np.array([cos(a),sin(a)])
    normal=np.array([cos(source[1]),sin(source[1])])
    for attempt in range(2):
        correction,old=dust_check(im,source,lip,d)
        if correction is not None: break
        if not attempt and old is None:
            correction=0
            break
        # Keep the right hand holding the brush in its ready position.
        # Lift the empty left hand and regrasp lower and nearer the neck.
        if not attempt:
            retry=lip_shaft(survey,source,True)
            retry=(retry[0]+old*normal,*retry[1:])
            again,_=scoop_plan(retry,brush,route)
            if again:
                trial=Motion()
                trial.q=m.q.copy()
                trial.go({-1:left[4][0]},13)
                for l,n in again[:6]: trial.go({-1:l},n)
                # Include all primary strokes, release, and the park reserve.
                reserve=Motion()
                reserve.q=trial.q.copy()
                for (l,n),(r,k) in zip(again[6:],right[6:]):
                    reserve.go({-1:l,1:r},max(n,k))
                if used+len(trial.moves)+len(reserve.moves)<=950:
                    m.q=trial.q
                    pan,left=retry,again
                    used+=len(trial.moves)
                    im=yield trial.take()
                    continue
        # A retry requires a confirmed destination. Set the broom down
        # when the pan is still absent or the second view is obscured.
        m.go({s:[*q[:6],.62] for s,q in zip((-1,1),m.q)},9)
        m.go({-1:[*left[4][0][:6],.62],1:[*right[4][0][:6],.62]},15)
        yield m.take()
        return
    if correction:
        corrected=scoop_plan(pan,brush,route,correction)
        if all(corrected) and all(abs(path[5][0][5]-q[5])<.01
                                  for path,q in zip(corrected,m.q)):
            left,right=corrected
    for (l,n),(r,k) in zip(left[6:-4],right[6:-4]):
        m.go({-1:l,1:r},max(n,k))
    # Swing the brush clear for inspection but keep the pan pitched.
    m.go({1:right[-4][0]},right[-4][1])
    used+=len(m.moves)
    im=yield m.take()
    expected=lip+(.064+correction)*d
    slide=.064
    # Spend at most one correction on a distant cube, leaving the
    # second for the lip even if the outlier has not moved. Allow
    # 141 rows for the diagonal pass, 42 for release, 14 to park clear.
    for attempt in range(2):
        target=finish_band(im,expected,d,wide=not attempt and used+141+42+14<=950,
                           span=span,second=attempt)
        if target is None: break
        lpath,rpath,advance=finish_push(pan,brush,route,target,slide)
        # If an outlier or angled corner is out of reach, try the central pass.
        if not (lpath and rpath):
            target=finish_band(im,expected,d)
            if target is None: break
            lpath,rpath,advance=finish_push(pan,brush,route,target,slide)
        if not lpath or not rpath: break
        # A new path can choose an equivalent wrist branch. Stay on the
        # one already holding the tool, including during the final release.
        for path,q in zip((lpath,rpath),m.q):
            shift=pi*round((q[5]-path[0][0][5])/pi)
            for row,n in path: row[5]+=shift
        if any(abs(row[5])>3.14 for row,n in lpath+rpath): break
        trial=Motion()
        trial.q=m.q.copy()
        for (l,n),(r,k) in zip(lpath,rpath):
            trial.go({-1:l,1:r},max(n,k))
        # Reserve the raised traverse as well as both parking motions.
        reserve=14 if retain_gap(brush,route,slide+advance)<.105 else 0
        if used+len(trial.moves)+reserve>950: break
        left,right=lpath,rpath
        for (l,n),(r,k) in zip(left[:-3],right[:-3]):
            m.go({-1:l,1:r},max(n,k))
        slide+=advance
        expected=target[0]+advance*d
        used+=len(m.moves)
        im=yield m.take()
    near=finish_band(im,expected,d,True)
    clear,right=retain_park(m,brush,route,slide,right,used)
    # Aim one cube width past the visible edge, leaving the brush clear.
    advance=min(near[1]+.024,retain_gap(brush,route,slide)-.085) if near and near[1]<.026 else 0
    if advance>0:
        rows=tray_settle(m,pan,route,slide,right,used+len(clear),advance)
        if rows:
            yield clear+rows
            return
    for (l,n),(r,k) in zip(left[-3:],right[-3:]):
        m.go({-1:l,1:r},max(n,k))
    yield clear+m.take()

def toast_axis(a):
    return np.array([cos(a),sin(a)]),np.array([-sin(a),cos(a)])

def toast_rim(im):
    # Fit either a common opening around a low divider, or two separate slots.
    holes=[]
    for c in cv2.findContours(np.uint8(im.min(2)>155),cv2.RETR_LIST,2)[0]:
        if cv2.contourArea(c,True)<650: continue
        p=np.float32(xy(*(c[:,0].T+.5),.155)).T.copy()
        o,(w,h),angle=cv2.minAreaRect(p)
        a=angle*pi/180-(w>h)*pi/2
        if .085<min(w,h)<.11 and .11<max(w,h)<.14:
            return np.array(o),a,.029,.155,.135
        if .018<min(w,h)<.038 and .14<max(w,h)<.18:
            for other,b in holes:
                if abs(a-b)<.06 and .046<hypot(*(o-other))<.06:
                    # Reproject the two separate mouths to the taller rim.
                    # The low pad corner reaches about 5 mm toward the short lever.
                    center=(o+other)/2
                    return np.array(xy(*uv(*center,.155),.161)),(a+b)/2,.026,.161,.115
            holes.append((np.array(o),a))

def toast_rack(im):
    # The repeating crust edges give the common bearing and first rail.
    r,g,b=im.astype(int).transpose(2,0,1)
    gold=(r>=234)&(r-b>49)&(g>208)
    _,label=cv2.connectedComponents(np.uint8(objects(im)))
    counts=np.bincount(label[gold])
    if len(counts)<2 or max(counts[1:])<180: return
    v,u=np.where(gold&(label==1+counts[1:].argmax()))
    p=np.array(xy(u+.5,v+.5,.102))
    angles=np.arange(-.6,.61,.01)
    x=np.array([np.cos(angles),np.sin(angles)]).T@p
    support=abs(np.exp(x*(2j*pi/.027)).mean(1))
    i=support.argmax()
    if support[i]<.15: return
    a=angles[i]
    across,along=toast_axis(a)
    edge=np.quantile(x[i],.01)+.004
    line=along@p[:,abs(x[i]-edge)<.0055]
    if len(line)>50 and np.ptp(line)>.085:
        return edge*across+(np.quantile(line,.99)-.055)*along,a

def toast_crust(im,rack,side,second):
    # Work inwards from either end. Refit the next crust after its neighbour
    # moves, checking line support along the known rack orientation.
    center,a=rack
    across,along=toast_axis(a)
    p=center+(.04+side*(.015 if second else .04))*across
    shifts=np.arange(-.012,.0121,.001)
    lines=p+shifts[:,None,None]*across+np.linspace(-.042,.042,41)[:,None]*along
    u,v=np.floor(uv(*lines.transpose(2,0,1),.102)).astype(int)
    if u.min()<0 or v.min()<0 or u.max()>=640 or v.max()>=480: return
    r,g,b=im[v,u].astype(int).transpose(2,0,1)
    good=(r>220)&(g>190)&(r-b>40)
    support=good.mean(1)
    if support.max()<.6:return
    if not second:return p
    return p+shifts[support>.75*support.max()].mean()*across

def slice_outer(im,rack):
    # The first lift can take an inner slice and leave a bare gap.
    # A broad exposed side can look golden there. Require a continuous
    # crust on both halves of the rack before moving the next grasp out.
    center,a=rack
    x,y=toast_axis(a)
    shifts=np.arange(.041,.097,.001)
    lines=center+shifts[:,None,None]*x+np.linspace(-.043,.045,45)[:,None]*y
    u,v=np.floor(uv(*lines.transpose(2,0,1),.102)).astype(int)
    if u.min()<0 or v.min()<0 or u.max()>=640 or v.max()>=480:return
    r,g,b=im[v,u].astype(int).transpose(2,0,1)
    gold=(r>=230)&(g>205)&(r-b>43)
    score=np.minimum(gold[:,:22].mean(1),gold[:,22:].mean(1))
    outer=shifts>=.068
    peak=score[outer].max()
    if peak>.75 and peak>score[~outer].max()+.15:
        return center+shifts[outer&(score>=.85*peak)].mean()*x

def crumb_source(p):
    # The rack fit uses a nominal plane. In the side-on handoff the
    # crust sits about 42 mm above the pads at their 80 mm pickup.
    # Intersect the same ray at that height for the distant donor.
    return np.array(xy(*uv(*p,.102),.122))

def toast_pass(src,yaw,rim,slot,direct,pitch,offset=0,opened=.36):
    # Keep a fixed tool pitch along the slice. Use a single arm if the
    # rightmost crust is in reach, otherwise exchange with diverging wrists.
    o,a,d,z,_=rim
    across,along=toast_axis(a)
    dst=o+slot*d*across+offset*along
    start=1 if direct else -1
    pickup=[]
    carry=[]
    def move(path,s,pose,g,n):
        p,t,h=pose
        x,y=toast_axis(t)
        k=1 if direct else -s
        shift=-.014 if direct else (-.023 if s<0 else .016)
        q=orient(s,np.r_[p+shift*y,h],np.r_[k*sin(pitch)*y,-cos(pitch)],np.r_[k*x,0],g)
        if q is None:return False
        path.append((s,q,n))
        return True
    def sweep(path,s,u,v,g,n,arc=False):
        p,t,h=u
        b,r,w=v
        for f in np.arange(1,n+1)/n:
            f=f*f*(3-2*f)
            lift=1-(1-f)**3 if arc else f
            if not move(path,s,(p+f*(b-p),t+f*(r-t),h+lift*(w-h)),g,1):return False
        return True

    top=src,yaw,.192 if direct else .205
    low=src,yaw,.080
    if not move(pickup,start,top,opened,30):return
    if not sweep(pickup,start,top,low,opened,36):return
    move(pickup,start,low,opened,5)
    move(pickup,start,low,.09,16)
    move(pickup,start,low,.09,7)
    if not sweep(pickup,start,low,top,.09,48):return
    if not direct:
        exchange=np.array([0,-.255])
        handoff=exchange,-pi/2,.205
        high=exchange,-pi/2,.270
        if not sweep(pickup,-1,top,handoff,.09,98):return
        if not move(carry,1,high,.56,28):return
        if not sweep(carry,1,high,handoff,.56,21):return
        # Establish contact, unload the donor, then finish closing.
        # Avoid commanding both hands fully shut on a single slice.
        move(carry,1,handoff,jaw(.006),17)
        move(carry,-1,handoff,jaw(.009),5)
        move(carry,1,handoff,.09,5)
        move(carry,-1,handoff,.52,10)
        if not sweep(carry,-1,handoff,high,.52,19):return
        carry.append((-1,CLEAR[0],23))
        if not sweep(carry,1,handoff,high,.09,21):return
        top=high
        a-=pi

    over=dst,a,z+.106
    # Raise the bottom edge above the housing before crossing its side.
    if not sweep(carry,1,top,over,.09,150 if direct else 100,arc=direct):return
    def lower(adjust):
        # Move along the slot while the lower corners are clear.
        path=[]
        aim=dst+adjust*along
        aligned=aim,a,z+.106
        insert=aim,a,z+.020
        if adjust and not sweep(path,1,over,aligned,.09,24 if adjust>.014 else 18):return
        if not sweep(path,1,aligned,insert,.09,43):return
        move(path,1,insert,.09,6)
        move(path,1,insert,.41,15)
        if not sweep(path,1,insert,aligned,.41,22):return
        return path
    if lower(0):return pickup,carry,lower

def toast_shift(im):
    # In the side-on handoff view, back-project the visible crust endpoints
    # onto the front face. Its horizontal error becomes longitudinal at drop.
    r,g,b=im[250:310,250:390].astype(int).transpose(2,0,1)
    # The donor shadows one end. Recover the dim crust by chroma
    # if no bright contour spans the width of a whole slice.
    for gold in [(r>205)&(g>160)&(r-b>22),(r>155)&(g>118)&(r-b>27)&(g-b>14)]:
        for c in cv2.findContours(np.uint8(gold),0,2)[0]:
            if cv2.contourArea(c)<320:continue
            x,y=xy(*(c[:,0].T+250.5))
            line=x*.15/(y+.41)
            if .085<np.ptp(line)<.125:
                return np.clip((line.min()+line.max())/2,-.018,.018)
    return 0

def slot_offset(im,rim,slot):
    # Locate the near lower corner before releasing the bread.
    o,a,d,z,_=rim
    x,y=toast_axis(a)
    p=o+slot*d*x
    u,v=np.rint(uv(*(p-.052*y),z+.026)).astype(int)
    if u<12 or u>=628 or v<18 or v>=462:return 0.
    r,g,b=im[v-18:v+18,u-12:u+12].astype(int).transpose(2,0,1)
    j,i=np.where((r>210)&(g>160)&(r-b>20))
    if len(i)<20:return 0.
    tip=i[j>=j.max()-2]
    ray=np.array(xy(u-11.5+tip.mean(),v-18.5+j.max()))+[0,.41]
    L=p+[0,.41]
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

def slot_high(im,rim,slot):
    # Look for exposed crust across the far half of the slot, projecting
    # to a plane 50 mm above the opening.
    o,a,d,z,_=rim
    x,y=toast_axis(a)
    r,g,b=im.astype(int).transpose(2,0,1)
    gold=(r>=220)&(g>180)&(r-b>24)
    # Require bread at the proposed regrasp as well as the high edge.
    p=o+(slot*d+.003)*x+.021*y
    i,j=np.rint(uv(*p,z+.044)).astype(int)
    if gold[j-3:j+4,i-4:i+5].sum()<32:return False
    v,u=np.where(gold)
    delta=np.array(xy(u+.5,v+.5,z+.05)).T-o-slot*d*x
    return ((abs(delta@x)<.023)&(delta@y>.021)&(delta@y<.065)).sum()>60

def slot_seat(rim,slot):
    # A slice caught on the front lip leans back into the slot. Grasp
    # above the divider, lift the low corner clear, then rotate upright.
    o,a,d,z,_=rim
    x,y=toast_axis(a)
    for pitch in (.35,.50,.65):
        plan=[]
        for dy,dz,turn,g,n in [
            (.021,.129,0,.55,27),(.021,.044,0,.55,20),
            (.021,.044,0,.09,15),(.021,.044,0,.09,5),
            (.023,.102,0,.09,19),(-.002,.109,.50,.09,24),
            (-.002,.026,.50,.09,26),(-.002,.026,.50,.41,14),
            (-.002,.121,.50,.41,18)]:
            target=np.r_[o+(slot*d+.003)*x+dy*y,z+dz]
            t=pitch+turn
            q=orient(1,target,np.r_[sin(t)*y,-cos(t)],np.r_[x,0],g)
            if q is None:break
            plan.append((q,n))
        else:return plan

def mug_bases(im,lab):
    for u,v,r,q in rims(im):
        x,y=xy(u,v,.014)
        if .055<xy(u+r,v,.014)[0]-x<.1:yield x,y
    # A post crossing the base can suppress its circle vote. Fit the
    # exposed lower arc at the sidewall height, below the top face.
    for c in cv2.findContours((lab>0).astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]:
        _,_,w,h=cv2.boundingRect(c)
        if h<100 or w<55:continue
        x,y=xy(*c[:,0].T,.010)
        use=y<y.min()+.105
        if use.sum()<30:continue
        x,y=x[use],y[use]
        a,b,d=np.linalg.lstsq(np.array([2*x,2*y,np.ones_like(x)]).T,x*x+y*y,rcond=None)[0]
        radius=sqrt(max(0,d+a*a+b*b))
        if .055<radius<.1 and np.median(abs(np.hypot(x-a,y-b)-radius))<.005:
            yield a,b


def mug_rack(im,lab):
    """Each peg is (pole x, pole y, tip height, horizontal reach, bearing)."""
    # Project the pole rising from each round base. Opposite side pegs
    # have a common tip height, so their metric midpoint lies on the pole.
    for x,y in mug_bases(im,lab):
        u,v=uv(x,y,.014)
        if not (0<=u<640 and 0<=v<480):continue
        a,b=uv(x,y,np.linspace(.06,.24,20))
        k=lab[int(v),int(u)]
        pole=lab[b.round().astype(int).clip(0,479),a.round().astype(int).clip(0,639)]
        if not k or (pole==k).mean()<.85:continue
        j,i=np.where(lab==k)
        use=(j>uv(x,y,.26)[1])&(j<uv(x,y,.092)[1])
        i,j=i[use],j[use]
        if not len(i):continue
        p=mug_ends(i,j,0)+[0,.41]
        axis=p.mean(0)
        z=.543*(1-axis@[x,y+.41]/(axis@axis))
        dx,dy=(p[1]-p[0])*(1-z/.543)/2
        length=hypot(dx,dy)
        if .06<length<.12 and .14<z<.23:
            return mug_pegs(x,y,z,length,atan2(dy,dx))
    return mug_tiers(im)


def mug_ends(i,j,z):
    tips=[]
    for sign in (-1,1):
        near=sign*i>=(sign*i).max()-1
        tips.append(xy(i[near].mean(),j[near].mean(),z))
    return np.array(tips)


def mug_pegs(x,y,z,length,yaw):
    # Front peg is one tier higher, perpendicular to the lower pair.
    return [(x,y,z,length,yaw+pi),(x,y,z,length,yaw),(x,y,z+.082,length,yaw-pi/2)]


def mug_tiers(im):
    # If the base is hidden, the paired pegs two tiers apart should
    # project to the same table coordinates. Check both ends and pole.
    h,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))
    # With a colour cast, green-channel contrast can still isolate
    # the lighter rack from the dark tabletop.
    warm=(h>13)&(h<34)&(s>31)&(v>100)
    bright=(im[:,:,1]>120)&(cv2.subtract(im[:,:,1],im[:,:,2])>20)
    for wood,op in ((warm,cv2.MORPH_OPEN),(bright,cv2.MORPH_CLOSE)):
        rack=mug_pairs(cv2.morphologyEx(wood.astype('uint8'),op,None))
        if rack:return rack


def mug_pairs(mask):
    _,labels,stats,_=cv2.connectedComponentsWithStats(mask)
    for k,(_,top,w,height,_) in enumerate(stats[1:],1):
        if height<120 or w<80:continue
        rows,cols=np.where(labels==k)
        # Nominal peg heights from unobstructed rack fits.
        upper=rows<top+65
        high=mug_ends(cols[upper],rows[upper],.347)
        x,y=high.mean(0)
        lower=(rows>uv(x,y,.25)[1])&(rows<uv(x,y,.10)[1])
        if lower.sum()<30:continue
        low=mug_ends(cols[lower],rows[lower],.183)
        if np.linalg.norm(low-high,axis=1).max()>.012:continue
        x,y=low.mean(0)
        dx,dy=(low[1]-low[0])/2
        length=hypot(dx,dy)
        if not .075<length<.10:continue
        u,v=uv(x,y,np.linspace(.13,.32,15))
        line=labels[v.round().astype(int).clip(0,479),u.round().astype(int).clip(0,639)]
        if (line==k).mean()>=.8:
            return mug_pegs(x,y,.183,length,atan2(dy,dx))


def mug_handles(im,lab):
    """Fit an upright wall to each silhouette and locate its projecting handle."""
    # Keep dark ceramics, thin handles and saturated edges omitted by the
    # shared mask. Reject isolated pixels and components touching the border.
    hue,sat,value=cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))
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
            if all(hypot(mug[0]-x,mug[1]-y)>r+mug[3] for x,y,_,r,*_ in mugs):
                yield mug
                mugs.append(mug)
                if len(mugs)==3:return


def mug_contours(mask,circles,require_rim=False):
    mask=cv2.morphologyEx(mask.astype('uint8'),cv2.MORPH_CLOSE,None)
    for contour in cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]:
        a,b,w,h=cv2.boundingRect(contour)
        if not (0<a<a+w<640 and 0<b<b+h<480 and 22<w<120 and 22<h<100):
            continue
        u,v=contour[:,0].T
        X,Y=xy(u,v)
        Y+=.41
        # Rectify to the table. The rim and foot project to two circles
        # whose centres are collinear with the camera's vertical axis.
        proposals=[]
        for i,j,r,q in circles:
            if a<=i<a+w and b<=j<b+h:
                x,y=xy(i,j)
                proposals.append((q,x,y+.41,xy(i+r,j)[0]-x))
        if require_rim and not proposals:continue
        # A textured or dark rim can have no Hough support. Its interior
        # still contains a disk touching the far end of the silhouette.
        x,y=X.mean(),Y.mean()
        distance=hypot(x,y)
        if distance<.1:continue
        c,s=x/distance,y/distance
        rectified=np.column_stack(((X-x)*s-(Y-y)*c,-(Y-y)*s-(X-x)*c))
        poly=np.round(rectified*500+80).astype('int32')
        patch=cv2.fillPoly(np.zeros((160,160),'uint8'),[poly],1)
        dist=cv2.distanceTransform(patch,cv2.DIST_L2,5)
        j,i=np.unravel_index(np.argmax(dist-np.arange(160)[:,None]*.08),dist.shape)
        t,p=(i-80)*.002,(80-j)*.002
        if not require_rim:
            proposals.append((0,x+t*s+p*c,y-t*c+p*s,dist[j,i]*.002))
        for q,x,y,r in proposals:
            d=hypot(x,y)
            if d<.1 or not .024<r<.078:continue
            along=(X*x+Y*y)/d
            t=(X*y-Y*x)/d
            height=.543*(1-along.min()/(d-r))
            # Reject rings on the table or the bottom of the mug. A
            # silhouette fit on a flared rim can underestimate the height.
            if not 0<height<.11 or (q and height<.024):continue
            height=np.clip(height,.052,.082)
            # On flared walls a rim-sized foot biases this estimate low.
            # Use both lower flanks to bound the correction.
            width=r
            if r*(1-height/.543)>.04:
                base=t[along<along.min()+.025]
                width=min(base.max(),-base.min())
                estimate=.543*(1-(along.min()+width)/d)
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
            protrusion=projected[poly[:,1].clip(0,159),poly[:,0].clip(0,159)]*.002
            salience=np.minimum(extra,.4*extra+protrusion)
            arc=np.median([np.roll(salience,k) for k in range(-2,3)],axis=0)
            arc[along<d-.72*height*d/.543]=0
            use=arc>max(.002,arc.max()*.7)
            # When the handle is entirely hidden, assume it is behind the lip.
            angle=atan2(y,x)
            # Small cylinder fit errors can highlight a whole flank. A
            # weak cue needs a protrusion beyond the opened body as well.
            if use.sum()>=3 and (arc.max()>.005 or np.median(protrusion[use])>.002):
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
            foot=d*scale-along.min()
            taper=0.
            if r>.04 and width<.75*r and .009<r-foot<.4*height:
                taper=min(.25,atan2(r-foot,height))
            yield x*scale,y*scale-.41,height,r,angle,taper
            break

def mug_pose(side,q):
    # Predicted tool point and local tool/jaw axes from the interpolated
    # commands. The gripper can sweep well below its two endpoints.
    base,b,c,d,e,f,_=q
    forward=np.array([-sin(base),cos(base),0])
    lateral=np.array([cos(base),sin(base),0])
    up=np.array([0.,0.,1.])
    angle=b-c-d
    axis=cos(angle)*forward-sin(angle)*up
    tool=cos(e)*axis+sin(e)*lateral
    finger=cos(f)*(cos(e)*lateral-sin(e)*axis)-sin(f)*(sin(angle)*forward+cos(angle)*up)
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
        if any(bottom<z+.012 and hypot(centre[0]-x,centre[1]-y)<r+w+.012
               for x,y,z,w,*_ in waiting):
            # Matched shoulder and wrist motion keeps tool orientation
            # fixed. Taper the lift to zero at both inspection and entry.
            for j,row in enumerate(path[:-1],1):
                row[arm,[1,3]]-=.16*sin(pi*j/len(path))**2
            break

def mug_plan(mug,peg,s,turn):
    # Choose which finger goes inside once for the entire transfer.
    x,y,h,r,t,_=mug
    X,Y=x-r*cos(t),y-r*sin(t)
    options=[]
    gap=.52 if r>.04 else .45
    for sign in (1,-1):
        yaw=t if sign>0 else t+pi
        low=ik(s,X,Y,h-.012,yaw,gap)
        high=ik(s,X,Y,h+.085,yaw,gap)
        if low is None or high is None or abs(high[5]-low[5])>pi:continue
        tilt=low[3]-low[1]+low[2]+pi/2
        if tilt>.28:continue
        views=mug_views(s,mug,high[5],sign)
        if len(views)<2:continue
        spins=[high[5]]+[q[5] for q,*_ in views]
        result=mug_thread(s,peg,turn,sign,spins[-1],mug_pair(h,r,[]))
        if result is None:continue
        score,delivery=result
        grasp=[(high,20),(low,12),(low[:6]+[.14],10),(high[:6]+[.14],26)]
        # Carrying a mug across the rack from inspection to entry risks
        # clipping another peg. Penalize starting behind the pole plane.
        _,p,f,tool,_=views[-1]
        centre=p+r*f+(.5*h-.012)*tool
        a,b,_,_,yaw=peg
        reach=(centre[0]-a)*cos(yaw)+(centre[1]-b)*sin(yaw)
        score+=8*max(0,-reach-.5*peg[3])
        # A hand reaching across the rack can hit the upright during the
        # initial swing from park, before reaching the mug.
        start=CLEAR[(s+1)//2]
        for u in np.linspace(.4,.95,12):
            point,_,_=mug_pose(s,start+u*(high-start))
            if hypot(point[0]-a,point[1]-b)<.045:
                score+=1
                break
        score+=4*tilt+cost(s,(X,Y))+.15*max(abs(np.diff(spins)))
        options.append((score,(grasp,views,sign,delivery)))
    if options:return min(options,key=lambda p:p[0])

def mug_pinch(side,mug,sign,views):
    # Align the pads with the wall. Keep the rim 12 mm up the pads and
    # lift vertically without changing the direction of the pinch.
    x,y,h,r,yaw,tilt=mug
    along=np.array([cos(yaw),sin(yaw),0])
    up=np.array([0.,0.,1.])
    tool=sin(tilt)*along-cos(tilt)*up
    jaw=sign*(cos(tilt)*along+sin(tilt)*up)
    p=[x,y,h]-r*along+.012*tool
    low=orient(side,p,tool,jaw,.52)
    high=orient(side,p+.097*up,tool,jaw,.52)
    if low is None or high is None or abs(high[5]-views[0][0][5])>pi:return
    return [(high,20),(low,12),(low[:6]+[.14],10),(high[:6]+[.14],26)]

def hang(m,im):
    lab=cv2.connectedComponents(objects(im).astype('uint8'))[1]
    pegs=mug_rack(im,lab)
    if not pegs:return
    mugs=list(mug_handles(im,lab))
    # Prefer complete assignments, then low tilt and small wrist turns.
    options=[]
    for i,peg in enumerate(pegs):
        choices=[]
        for mug in mugs:
            for side in (-1,1):
                for turn in ([1,-1] if i==2 else [2*i-1]):
                    result=mug_plan(mug,peg,side,turn)
                    if result:
                        score,plan=result
                        choices.append((score,side,mug,turn,plan))
        options.append(choices)

    def assign(i,used):
        if i==len(options):return 0,[]
        cost,plans=assign(i+1,used)
        for score,side,mug,turn,plan in options[i]:
            if mug in used:continue
            rest,tail=assign(i+1,used|{mug})
            if score-10+rest<cost:
                a,b,z,_,yaw=pegs[i]
                approach=(mug[0]-a)*cos(yaw)+(mug[1]-b)*sin(yaw)
                cost,plans=score-10+rest,[(z,approach,side,plan,mug,pegs[i],turn)]+tail
        return cost,plans
    # Large wrist rotations can extend a transfer. Reserve time for each
    # later grasp and both parks in episode(), keeping all path endpoints.
    def pace(path,limit):
        if len(path)<=limit:return path
        ticks=np.linspace(0,len(path)-1,limit)
        return np.array([np.interp(ticks,np.arange(len(path)),q) for q in zip(*path)]).T.tolist()

    occupied=[]
    # Cross the rack before placing the nearer mug. Front tier goes last.
    plans=sorted(assign(0,set())[1],key=lambda p:p[:2])
    # Reserve 15 extra steps per tapered wall, including a pause before
    # opening. Three transfers still fit in 800 steps with both parks.
    remaining=750-24+15*sum(p[4][5]>0 for p in plans)
    for i,(_,_,side,plan,mug,peg,turn) in enumerate(plans):
        reserve=220*(len(plans)-i-1)
        h,r=mug[2:4]
        grasp,views,sign,delivery=plan
        if mug[5]:
            grasp=mug_pinch(side,mug,sign,views) or grasp
        for q,n in grasp:
            m.go({side:q},n)
        rays=[]
        images=[]
        for command,p,f,t,n in views:
            m.go({side:command},n)
            m.go({},5)
            path=pace(m.take(),remaining-reserve-(70 if images else 100))
            remaining-=len(path)
            seen=yield path
            images.append((seen,p,f,t,h,r))
            line=mug_sight(seen,p,f,t,h,r)
            if line is not None:
                rays.append(line)
        pivot=mug_pair(h,r,rays)
        if len(rays)<2 or pivot[2]==0 or min(p[0] for p,*_ in rays)<1.5*r:
            # Marks near the pinch or inconsistent across the pair can
            # imitate a hole. Require support in both views to replace it.
            extra=[mug_sight(*frame,im) for frame in images]
            if all(extra) and sum(ray[3] for ray in extra)>3:
                correction=mug_pair(h,r,extra,recovered=True)
                # Keep the path when the change is smaller than the
                # two-ray intersection tolerance.
                if correction and np.linalg.norm(np.subtract(correction,pivot))>.008:
                    pivot=correction
        if pivot[2]!=0:
            pivot=mug_clearance(pivot,im,*images[-1][:4])
        wrist=m.q[(side+1)//2,5]
        approach=mug_thread(side,peg,turn,sign,wrist,pivot,occupied,pegs[2])
        for j,(q,n) in enumerate(approach[1] if approach else delivery):
            if mug[5]:
                if j==3:m.go({},2)
                n+=(8,3,2,0,0)[j]
            m.go({side:q},n)
            if j==0:
                mug_overfly(m.moves,side,sign,h,r,[p[4] for p in plans[i+1:]])
        path=pace(m.park(),remaining-reserve)
        remaining-=len(path)
        clear=yield path
        if clear is not None and mug_changed(im,clear,peg):
            a,b,z,L,yaw=peg
            # Keep later placements clear of the suspended bowl.
            occupied.append(np.array([a+.7*L*cos(yaw),b+.7*L*sin(yaw),z-.05]))

def mug_changed(before,after,peg):
    # Compare only after both arms have retracted. A changed neighbourhood
    # is evidence of an obstacle, not a guarantee of a secure attachment.
    a,b,z,L,yaw=peg
    x,y=uv(a+(L-.018)*cos(yaw),b+(L-.018)*sin(yaw),z-.01)
    i,j=round(x),round(y)
    if not (13<=i<627 and 13<=j<467):return False
    roi=np.s_[j-13:j+14,i-13:i+14]
    return (cv2.absdiff(before[roi],after[roi]).max(2)>32).mean()>.14

def mug_views(s,mug,wrist,sign):
    # Present the grip at two elevations relative to the camera. The
    # second view faces the camera more directly and reduces parallax.
    x,_,_,r,_,_=mug
    p=np.array([s*np.clip(s*x,.17,.34),-.215,.172])
    away=np.array([p[0],p[1]+.41,0])
    away/=np.linalg.norm(away)
    axis=np.array([away[1],-away[0],0])
    options=[]
    for f in (axis,-axis):
        views=[]
        for tilt,n in ((.12,29),(.74,16)):
            t=-sin(tilt)*away-[0,0,cos(tilt)]
            q=orient(s,p,t,sign*f,.14)
            if q is None:continue
            u,v=uv(*(p+(2*r+.01)*f+.02*t))
            if 26<u<614 and 26<v<454:
                views.append((q,p,f,t,n))
        if len(views)!=2:continue
        rolls=[wrist]+[entry[0][5] for entry in views]
        spin=max(abs(np.diff(rolls)))
        if spin<pi:options.append((spin,views))
    return min(options,key=lambda pair:pair[0])[1] if options else []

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
    if np.linalg.norm(k)>.8:return (*default,0.)
    return (*(default+np.clip(p-default,-.02,.02)),0.)

def mug_thread(s,peg,turn,sign,wrist,pivot,occupied=(),front=None):
    # Keep the measured hole on the same rising line throughout entry.
    a,b,z,L,yaw=peg
    across,down,depth=pivot
    radial=np.array([cos(yaw),sin(yaw),0])
    tangent=turn*np.array([-sin(yaw),cos(yaw),0])
    tip=np.array([a,b,z])+L*radial
    # The wrist can hit the higher front peg as the loop advances
    # onto either lower peg. Measure from the tool axis to that tip.
    obstacle_tip=None
    if front and z<front[2]:
        x,y,h,w,angle=front
        obstacle_tip=np.array([x+w*cos(angle),y+w*sin(angle),h])
    # Approximate the swivel of the handle about the centre of the cup.
    delta=atan2(depth,.6*across)
    options=[]
    for elevation in (.32,.16,0,-.16,-.32,-.48,-.64):
        # Rotate about the peg to clear the rack and improve reach.
        lean=sin(elevation)*radial-[0,0,cos(elevation)]
        for bank in (0,.16,.32,.48,.64,.8,.96,1.08,1.2,-.16,-.32):
            t=cos(bank)*lean+sin(bank)*tangent
            f=cos(bank)*tangent-sin(bank)*lean
            f=cos(delta)*f-sin(delta)*np.cross(f,t)
            grip=tip-across*f-down*t-depth*np.cross(f,t)
            poses=[]
            for d in (.047,0,-.03):
                target=grip+d*(radial+[0,0,.39])
                q=orient(s,target,t,sign*f,.14)
                if q is None:break
                poses.append(q)
            if len(poses)<3:continue
            out=orient(s,target-.05*t,t,sign*f,.45)
            if out is None:continue
            spin=max(abs(np.diff([wrist]+[p[5] for p in poses]+[out[5]])))
            if spin>pi:continue
            release=poses[-1][:6]+[.45]
            cost=(elevation-.35)**2+.4*bank*bank+.12*spin
            if obstacle_tip is not None:
                offset=target-obstacle_tip
                gap=np.linalg.norm(offset-np.clip(offset@t,.055,.174)*t)
                cost+=50*max(0,.022-gap)
            centre=target+.5*across*f+.02*t
            for obstacle in occupied:
                cost+=15*max(0,.115-np.linalg.norm(centre-obstacle))
            path=[(poses[0],38),(poses[1],15),(poses[2],12),(release,8),(out,12)]
            options.append((cost,path))
    if options:return min(options,key=lambda x:x[0])

def mug_sight(im,point,axis,tool,h,r,empty=None):
    if im is None:return
    # In the gripper frame each observed hole defines a ray. With the peg
    # normal as depth, the two coordinates across the peg are linear in depth.
    eye=np.array([0.,-.41,.543])
    basis=np.array([axis,tool,np.cross(axis,tool)])
    origin=basis@(eye-point)
    guess=np.array([2*r+.012,.45*h-.010])
    proposals=[]
    blurred=cv2.GaussianBlur(im,(3,3),.7)
    edge=cv2.Canny(blurred,35,100)
    _,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV))
    masks=[objects(im).astype('uint8'),edge,cv2.Canny(im,55,110),
           cv2.Canny(s,50,100),cv2.Canny(v,40,100)]
    # Inside a loop the stationary table or rack shows through. Where the
    # original mug occluded that background, try colour boundaries as well.
    size,low,area_cap,penalty=32,-.033,140,100
    if empty is not None:
        diff=cv2.absdiff(empty,im).max(2)
        masks.extend([diff>20,diff>40,v>165,v>180,v>195,s>190])
        size,low,area_cap,penalty=40,-.055,120,65
    for mask in masks:
        mask=mask.astype('uint8',copy=False)
        for c in cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]:
            x,y,w,H=cv2.boundingRect(c)
            area=cv2.contourArea(c,True)
            if min(w,H)<5 or max(w,H)>size or area<.3*w*H:continue
            u,v=x+(w-1)*.5,y+(H-1)*.5
            d=basis@(np.array([*xy(u,v),0])-eye)
            if abs(d[2])<.12:continue
            slope=d[:2]/d[2]
            pivot=origin[:2]-slope*origin[2]
            dx,dy=pivot-guess
            if -.042<dx<.024 and low<dy<.043:
                proposals.append((pivot,slope,area,(u,v)))
    if not proposals:return
    ranked=[]
    for p,k,a,xy0 in proposals:
        votes=sum(np.linalg.norm(q-p)<.005 for q,*_ in proposals)
        ranked.append((votes+.025*min(a,area_cap)-np.linalg.norm(p-guess)*penalty,p,k,a,xy0))
    score,p,k,a,loc=max(ranked,key=lambda f:f[0])
    if score>-.5:
        return p,k,loc,score

def mug_clearance(pivot,empty,seen,p,f,t):
    # A narrow, tapered opening may have its bounding-box centre almost
    # on the inner wall. Rectify the second view onto the measured plane
    # and seek space for the peg, keeping the two-view estimate if clear.
    basis=np.array([f,t,np.cross(f,t)])
    x,y=map(round,uv(*(p+basis.T@pivot)))
    if not (36<=x<=604 and 36<=y<=444):return pivot
    crop=np.s_[y-36:y+36,x-36:x+36]
    mask=(cv2.absdiff(empty[crop],seen[crop]).max(2)>20).astype('uint8')
    origin=basis@(np.array([0,-.41,.543])-p)
    for contour in cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]:
        if cv2.contourArea(contour,True)<=0 or cv2.pointPolygonTest(contour,(36,36),False)<0:
            continue
        u,v=contour[:,0].T
        X,Y=xy(u+x-36,v+y-36)
        rays=basis@np.array([X,Y+.41,np.full_like(X,-.543)])
        if np.min(abs(rays[2]))<.12:continue
        points=origin[:2,None]+rays[:2]*(pivot[2]-origin[2])/rays[2]
        poly=np.round((points.T-pivot[:2])*1000+40).astype('int32')
        shape=cv2.fillPoly(np.zeros((80,80),'uint8'),[poly],1)
        gap=cv2.distanceTransform(shape,cv2.DIST_L2,5)
        if gap[40,40]>=8:break
        i,j=cv2.minMaxLoc(gap-.2*np.hypot(*np.indices(gap.shape)-40))[3]
        if gap[j,i]>=7 and hypot(i-40,j-40)<=7:
            return pivot[0]+.001*(i-40),pivot[1]+.001*(j-40),pivot[2]
    return pivot

def crown_axis(im,base):
    # Rectify the wooden foot. The pole lies behind its centre and
    # the crown projects towards the front, along the short axis.
    if im is not None:
        wood=np.uint8(np.all(im>[184,110,78],axis=2))
        for c in cv2.findContours(wood,0,2)[0]:
            if cv2.contourArea(c)<800:continue
            p=np.float32(xy(*(c[:,0].T+.5),.021)).T
            center,(w,h),angle=cv2.minAreaRect(p)
            if hypot(*(center-base))>.065:continue
            if .14<max(w,h)<.205 and .065<min(w,h)<.12:
                yaw=(angle-90*(h>w))*pi/180
                if abs(yaw)<pi/4:
                    forward=np.array([-sin(yaw),cos(yaw)])
                    return center+.026*forward,yaw
    return base,0

def desktop_transfer(m,base,arch,im=None):
    if base is None or arch is None:return
    base,yaw=crown_axis(im,base)
    handoff=False
    if cost(-1,arch)>.462:
        mid=np.array([-.106,-.166])
        # Tilt the right wrist away from the keyboard on approach.
        path=[]
        for point,z,pitch,grip,n in (
            (arch,.115,.29,.45,22),(arch,.024,.29,.45,11),
            (arch,.024,.29,.13,8),(arch-[0,.033],.098,.18,.13,15),
            (mid,.098,0,.13,23),(mid,.025,0,.13,9),
            (mid,.025,0,.45,7),(mid,.098,0,.45,8)):
            t=[0,sin(pitch),-cos(pitch)]
            gap=[0,cos(pitch),sin(pitch)]
            q=orient(1,(*point,z),t,gap,grip) if pitch else ik(1,*point,z,pi/2,grip)
            path.append((q,n))
        if all(q is not None for q,n in path):
            for q,n in path:m.go({1:q},n)
            # Stage the left arm as the right withdraws. Stop well
            # short of the mid-table band so it stays visible.
            ready=orient(-1,(*mid,.10),[0,0,-1],[0,1,0],.67)
            m.go({1:CLEAR[1],-1:.55*CLEAR[0]+.45*np.array(ready)},10)
            m.go({},2)
            im=yield m.take()
            actual=worktop(im)[1]
            if actual is None or cost(-1,actual)>.465:
                return (yield m.park())
            arch=actual
            handoff=True
    # The band starts flat. Pitch through a quarter turn to hang it vertically.
    path=[]
    def at(point,z,angle,grip,n,turn=0):
        x,y=-sin(turn),cos(turn)
        t=[x*sin(angle),y*sin(angle),-cos(angle)]
        gap=[x*cos(angle),y*cos(angle),sin(angle)]
        q=orient(-1,(*point,z),t,gap,grip)
        path.append((q,n))
    at(arch,.10,0,.67,14 if handoff else 24)
    at(arch,.019,0,.61,12)
    at(arch,.019,0,.10,12)
    at(arch,.053,0,.10,9)
    forward=np.array([-sin(yaw),cos(yaw)])
    for i in np.linspace(0,1,58)[1:]:
        a=i*i*(3-2*i)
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
    if all(q is not None for q,n in path):
        for q,n in path:m.go({-1:q},n)
        return (yield m.park())
    if handoff:
        return (yield m.park())

def orient(s,p,t,n,g):
    """Arbitrary normalized tool direction t and jaw direction n."""
    x,y,z=np.asarray(p)-[.3*s,-.45,.1005]-.17395*np.asarray(t)
    r=hypot(x,y)
    if r<.001:return
    r=sqrt(r*r-.0005**2)
    base=atan2(-x,y)+atan2(.0005,r)
    forward=np.array([-sin(base),cos(base),0])
    side=np.array([cos(base),sin(base),0])
    theta=atan2(-t[2],forward@t)
    rotation=asin(float(np.clip(side@t,-1,1)))
    axis=cos(theta)*forward-[0,0,sin(theta)]
    normal=-sin(theta)*forward-[0,0,cos(theta)]
    gap=cos(rotation)*side-sin(rotation)*axis
    roll=atan2(normal@n,gap@n)
    if abs(roll)>3.14:return
    x,z=r-.02-.06775*cos(theta),z+.06775*sin(theta)
    a,b=.264,hypot(.245,.056)
    c=(a*a+b*b-x*x-z*z)/(2*a*b)
    if abs(c)>1:return
    angle=acos(c)
    shoulder=pi-atan2(z,x)-atan2(b*sin(angle),a-b*c)
    elbow=angle-atan2(.056,.245)
    return [base,shoulder,elbow,shoulder-elbow-theta,rotation,roll,g]

def worktop(im):
    # Key deck, dark riser and the arched band next to the cups.
    screen=None
    base=None
    arch=None
    black=(im.max(2)<65)
    for c in cv2.findContours(np.uint8(black),0,1)[0]:
        x,y,w,h=cv2.boundingRect(c)
        if 28<w<90 and 42<h<110 and .09<cv2.contourArea(c)/(w*h)<.34 and x>50:
            pts=c[:,0]
            if y+h<225:
                u,v=pts[pts[:,1]>y+h-6].mean(0)
                base=np.array(xy(u,v,.021))+[0,-.028]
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
            edge=np.nonzero(rows[y:y+30])[0]
            if len(edge):
                arch=np.array(xy(far,y+edge.mean(),.035))
    white=(im.min(2)>126)&(np.ptp(im,2)<68)
    white[:147]=False
    for c in cv2.findContours(np.uint8(white),0,2)[0]:
        x,y,w,h=cv2.boundingRect(c)
        if cv2.contourArea(c)>1280 and 65<w<120 and 143<y<205 and 235<x<405:
            p=np.float32(xy(*c[:,0].T,.061)).T
            center,(a,b),angle=cv2.minAreaRect(p)
            if not .152<max(a,b)<.225 or min(a,b)<.094:continue
            angle=(angle-90*(a<b))*pi/180
            if abs(angle)>pi/4:continue
            axis=np.array([cos(angle),sin(angle)])
            screen=np.array(center),np.array([-axis[1],axis[0]]),max(a,b),min(a,b)
    return base,arch,screen

def close_lid(m,screen):
    center,f,width,depth=screen
    hinge=center+.5*depth*f
    palm=.105
    # Approach from beyond the hinge and press the back of the display.
    plan=[]
    for angle in np.linspace(-.55,pi/2,32):
        point=hinge-palm*sin(angle)*f+.014*f
        # A tilted wrist must clear the display top before sweeping down.
        height=.081+palm*cos(angle)+.042*max(0,-sin(angle))
        q=ik(1,*point,height,0,.13)
        if q is None: return
        plan.append(q)
    q=ik(1,*(hinge+.065*f),.233,0,.13)
    if q is None:return
    m.go({1:q},23)
    m.go({1:plan[0]},8)
    for q in plan:m.go({1:q},2)
    # Continue the last lid contact towards the front to expose a lip.
    pull=ik(1,*(point-.032*f),.088,0,.13)
    if pull is not None:m.go({1:pull},14)
    up=ik(1,*(point-.032*f),.169,0,.32)
    if up is not None:m.go({1:up},14)
    yield m.park()

def dock_target(im):
    edges=cv2.Canny(im,155,310)
    # The slotted stand has a pair of long parallel rails and a short foot.
    cands=[]
    for c in cv2.findContours(cv2.morphologyEx(edges,cv2.MORPH_CLOSE,None,iterations=2),0,2)[0]:
        x,y,w,h=cv2.boundingRect(c)
        if h<37 or h>95 or w>89 or not 370<x<555 or not 135<y<294:continue
        box=np.float32(xy(*c[:,0].T,.04)).T
        center,(a,b),angle=cv2.minAreaRect(box)
        if not .08<max(a,b)<.175 or min(a,b)<.021:continue
        angle=(angle+90*(b>a))*pi/180
        t=np.array([cos(angle),sin(angle)])
        if t[1]<0:t=-t
        # Only the near and left edges are on the thin metal foot.
        # Raised rails bias the opposite edges outwards by parallax.
        r=np.array([t[1],-t[0]])
        foot=np.array(xy(*(c[:,0].T+.5),.003)).T
        slot=(min(foot@r)+.027)*r+(min(foot@t)+.068)*t
        cands.append((abs(max(a,b)-.128)+abs(min(a,b)-.06),slot,t))
    if cands:return min(cands,key=lambda c:c[0])[1:]

def edge_pose(im,screen):
    center,axis,width,depth=screen
    # Once closed, the two bright faces project almost to a rectangle.
    white=(im.min(2)>155)&(np.ptp(im,2)<60)
    for c in cv2.findContours(np.uint8(white),0,1)[0]:
        if cv2.contourArea(c)<1850:continue
        p=np.float32(xy(*(c[:,0].T+.5),.082)).T
        o,(w,h),a=cv2.minAreaRect(p)
        if .8*width<max(w,h)<1.15*width and .109<min(w,h)<.17 and hypot(*(o-center))<.11:
            a=(a-90*(w<h))*pi/180
            return np.array(o),np.array([-sin(a),cos(a)]),max(w,h),min(w,h)

def file_laptop(m,screen,dock):
    if dock is None:return
    center,f,width,depth=screen
    lip=depth/2-.009
    front=center-lip*f
    slot,direction=dock
    slot=slot+.008*direction
    across=np.array([-direction[1],direction[0]])
    left=np.array([-1.,0])
    pivot=np.array([-.017,-.211])
    receive=pivot-lip*left
    offer=pivot+lip*left
    def hand(s,p,z,d,g,angle=0):
        tool=[*d*cos(angle),-sin(angle)]
        normal=np.array([*d*sin(angle),cos(angle)])
        return orient(s,(*p,z),tool,-s*normal,g)
    path=[]
    def add(n,l,r):
        path.append((n,{-1:l,1:r}))

    # Turn the offered computer in the horizontal plane. Keep the receiving
    # hand back until the left wrist has cleared its approach.
    stage=receive-.032*left
    wait=hand(1,stage,.166,left,.58)
    if wait is None:return
    q=CLEAR[1]
    approach=front-.05*f
    start=hand(-1,approach,.13,f,.49)
    if start is None or abs(start[3])>2:return
    add(19,start,q)
    add(9,hand(-1,approach,.074,f,.49),q)
    add(14,hand(-1,front,.074,f,.49),q)
    add(10,hand(-1,front,.074,f,.13),q)
    for t in np.linspace(0,1,21)[1:]:
        add(1,hand(-1,front,.074+.092*t*t*(3-2*t),f,.13),q)
    for t in np.linspace(0,1,48)[1:]:
        a=t*t*(3-2*t)
        d=(1-a)*f-a*left
        d=d/np.linalg.norm(d)
        p=(front+lip*f)*(1-a)+pivot*a-lip*d
        b=max(0,2*t-1)
        ready=CLEAR[1]+b*b*(3-2*b)*(wait-CLEAR[1])
        add(1,hand(-1,p,.166,d,.13),ready)
    l=hand(-1,offer,.166,-left,.13)
    add(12,l,hand(1,receive,.166,left,.57))
    q=hand(1,receive,.166,left,.125)
    add(9,l,q)
    add(7,hand(-1,offer,.166,-left,.56),q)
    l=hand(-1,offer+.025*left,.166,-left,.56)
    if l is None:return
    add(8,l,q)
    # Gripping the hinge allows the opposite edge to enter the slot first.
    for t in np.linspace(0,1,54)[1:]:
        a=t*t*(3-2*t)
        d=(1-a*a)*left+a*a*across
        d=d/np.linalg.norm(d)
        angle=a*pi/2
        p=receive*(1-a)+slot*a-a*.047*cos(angle)*d-[0,.023*sin(pi*a)]
        add(1,l+a*(CLEAR[0]-l),hand(1,p,.166+.027*a+.024*sin(a*pi),d,.125,angle))
    # Let the leading edge stop swinging above the rails before insertion.
    add(6,CLEAR[0],hand(1,slot,.193,across,.125,pi/2))
    z=depth-.005
    for t in np.linspace(0,1,21)[1:]:
        add(1,CLEAR[0],hand(1,slot,.193+(z-.193)*t*t*(3-2*t),across,.125,pi/2))
    add(9,CLEAR[0],hand(1,slot,z,across,.52,pi/2))
    add(8,CLEAR[0],hand(1,slot,.194,across,.52,pi/2))
    if any(q is None for n,targets in path for q in targets.values()):return
    for n,q in path:m.go(q,n)
    yield m.take()

def store_gear(m,im):
    base,arch,screen=worktop(im)
    dock=dock_target(im)
    cleared=yield from desktop_transfer(m,base,arch,im)
    if cleared is not None:
        screen=worktop(cleared)[2] or screen
        if dock is None:dock=dock_target(cleared)
    if screen is None or dock is None:return
    for path in close_lid(m,screen):
        im=yield path
    closed=edge_pose(im,screen)
    if closed is None:return
    yield from file_laptop(m,closed,dock)

def pivot_pose(im,pad):
    # Fit the whole cap and stem. A box around three outer corners can
    # agree on width while missing the stem heading by several degrees.
    p=pivot_fit(im,pad)
    return hinge_pose(im,pad) if p is None else p

def donor_edge(im,rack,p,relay):
    # After the first lift an inner slice can lean against its neighbour.
    # Compare the two exposed ends at the center and both open finger pads.
    base,a=rack
    x,y=toast_axis(a)
    pads=np.array([-.017,0,.017])[:,None]+np.array([-.002,0,.002])
    strips=np.array([p,base])[:,None,None]+pads[:,:,None]*x
    lines=strips[:,:,:,None]+np.linspace(-.042,.042,41)[:,None]*y
    u,v=np.floor(uv(*np.moveaxis(lines,-1,0),.102)).astype(int)
    if u.min()<0 or v.min()<0 or u.max()>=640 or v.max()>=480:return p
    r,g,b=np.moveaxis(im[v,u].astype(int),-1,0)
    support=((r>220)&(g>190)&(r-b>40)).mean((2,3))
    left,center,right=support.T
    clear=center-np.maximum(left,right)
    # A dark stripe by itself is ambiguous. Require stronger evidence
    # to move the direct pickup across the whole rack.
    occluded=clear[0]<0 if relay else clear[0]<-.2 and center[0]<.7
    if occluded and clear[1]>.35 and center[1]>.8:return base
    return p


def toast(m,im):
    rim=toast_rim(im)
    rack=toast_rack(im)
    if not rim or not rack:return
    exchanged=False
    for slot in (1,-1):
        # Move the leading end out of the rack first, including on the
        # exchange route. Fall back to the opposite edge if it is hidden.
        outer=slice_outer(im,rack) if exchanged else None
        p=outer if outer is not None else toast_crust(im,rack,1,slot<0)
        if p is None:p=toast_crust(im,rack,-1,False)
        if p is None:return
        if slot<0 and outer is None:p=donor_edge(im,rack,p,exchanged)
        # At full reach a steep approach can deflect an upright slice.
        # Try the closer top-edge projection before changing hands.
        crust=crumb_source(p)
        start=crust if exchanged else p
        for direct,pitch,src in [(True,.55,start),(True,.70,start),
                                 (True,.70,crust),(False,.59,crust),
                                 (True,.82,start),(True,.92,start)]:
            args=src,rack[1],rim,slot,direct,pitch
            # An isolated upright slice leaves room for a wider approach.
            plan=toast_pass(*args,opened=.46 if outer is not None else .36)
            if plan:break
        else:return
        exchanged=not direct
        pickup,carry,lower=plan
        for s,q,n in pickup:m.go({s:q},n)
        view=yield m.take()
        if not direct:
            adjusted=toast_pass(*args,toast_shift(view))
            if adjusted:_,carry,lower=adjusted
        for s,q,n in carry:m.go({s:q},n)
        correction=0
        if direct:
            view=yield m.take()
            correction=slot_offset(view,rim,slot)
        descent=lower(correction)
        if not descent and correction>.014:descent=lower(.014)
        for s,q,n in descent or lower(0):m.go({s:q},n)
        im=yield m.park()
        if direct and slot_high(im,rim,slot):
            recovery=slot_seat(rim,slot)
            if recovery:
                for q,n in recovery:m.go({1:q},n)
                im=yield m.park()

    # Keep the wrist in front of the housing along the vertical lever track.
    o,a,_,_,distance=rim
    x,y=toast_axis(a)
    pitch,low,retreat=.79,.049,0
    if distance<.12:
        # Pitch the pad over the short tab without touching the housing.
        # Leave horizontally above the lower stop before lifting.
        pitch,distance,low,retreat=1.16,.122,.066,.038
    p=o-distance*y
    stroke=[]
    for i,z in enumerate(np.r_[np.linspace(.228,low,54),np.linspace(low,.228,36)]):
        if i>=54 and retreat:
            f=(i-53)/36
            p=o-(distance+retreat*min(1,3*f))*y
            z=low+(.228-low)*max(0,1.5*f-.5)
        q=orient(1,np.r_[p,z],np.r_[sin(pitch)*y,-cos(pitch)],np.r_[x,0],.16)
        if q is None:return
        stroke.append((q,28 if i==0 else 5 if i in (53,54) else 1))
    for q,n in stroke:m.go({1:q},n)
    yield m.park()

def pour(m,im):
    V=list(vessels(im,True))
    B=[p for p in V if p[2]>max(.14,4*p[4]) and p[3]<.8*p[4]]
    if not B:return
    x,y,h,r,*_=max(B,key=lambda p:p[2]+.035*p[5])
    C=[p for p in V if p[3]>1.5*r and p[2]<.75*h and hypot(p[0]-x,p[1]-y)>.085]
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
    for i,t in enumerate(np.r_[np.linspace(0,1,81),np.linspace(1,0,61)]):
        u=-s*2.52*t*t*(3-2*t)
        f=asin(.073*sin(u)/D)
        A=atan2(b+.45,a-o)+f
        H=c+.045+h*max(0,cos(u))**2-.05*cos(u)
        path.append((o+D*cos(f)*cos(A),D*cos(f)*sin(A)-.45,H,u,g,35 if not i else 21 if i==81 else 1))
    plan=[]
    for x,y,z,u,j,n in path:
        q=ik(s,x,y,z,0,j,1.5707)
        if q is None:return
        q[5]=u
        plan.append(q)
    for q,p in zip(plan,path):m.go({s:q},p[-1])
    for q,n in zip(plan[3::-1],(30,24,11,11)):m.go({s:q},n)
    yield m.take()

def stack(m,im,bowls):
    parts=list(dishes(im) if bowls else blocks(im))[:3]
    if len(parts)!=3:return
    d=np.median([p[2] for p in parts])
    def rank(p):
        return max(min(max(cost(s,p),cost(s,q)) for s in (-1,1)) for q in parts),p[1]
    base=min(parts,key=rank)
    if bowls:
        # At the end of a long reach the hand rolls the nested rims.
        # Compare actual rim contacts with starting a tower in shared reach.
        def reach(p):
            rim=p[0],p[1]-.95*d
            return max(min(max(cost(s,rim),cost(s,(x,y-.95*r))) for s in (-1,1))
                       for x,y,r in parts)
        if reach(base)>.55:
            def space(p):
                return min(hypot(p[0]-x,p[1]-y)-d-r for x,y,r in parts)
            candidates=[(x,y) for x in (0,.055,-.055) for y in (-.162,-.222,-.267)]
            target=max(candidates,key=lambda p:min(.04,space(p))-.48*reach(p))
            if space(target)>.025 and reach(target)<reach(base)-.075:
                base=target
    if not bowls and rank(base)[0]>.50:
        # A distant tower would force the other arm to lay a tilted cube.
        # Start a new one instead, leaving the approach free on both sides.
        places=[(x,y) for x in (0,.075,-.075) for y in (-.208,-.267)]
        base=max(places,key=lambda b:min(hypot(b[0]-x,b[1]-y) for x,y,_ in parts))
        first=0
    elif len(base)==2:
        first=0
    else:
        parts.remove(base)
        first=1
    retries=2 if first else 1
    for level,p in enumerate(sorted(parts,key=lambda p:-p[1]),first):
        if bowls:
            a,b=p[2]*.95,d*.95
            z,w,h=.52*d,.001,.072+.024*(level-1) if level else .006
            src=p[0],p[1]-a,z,pi/2
            dst=base[0],base[1]-b,z+h,pi/2
        else:
            w=d
            src=*p[:2],.017,0
            dst=*base[:2],.022+level*d,0
        for repeat in range(2):
            if not m.transfer(src,dst,w): break
            path=m.park()
            for k in range(0,len(path),28):
                im=yield path[k:k+28]
            if repeat:
                retries-=1
                break
            if not retries:break
            for x,y,r in (dishes(im) if bowls else cubes(im)):
                if hypot(x-p[0],y-p[1])<d and hypot(x-base[0],y-base[1])>1.2*d:
                    if bowls:
                        src=(x,y-.94*r,.44*d,pi/2)
                    else:
                        src=(x,y,.015,pi/2)
                        w*=.87
                    break
            else:
                break

def doll_row(items):
    # Leave the whole row clear of the as-yet unsorted bodies. Use a
    # different part of the common workspace to transfer between hands.
    best=-1
    for y in (-.145,-.205,-.28,-.105,-.31):
        for b in (0,-.041,.041):
            row=[(u*.118+b,y) for u in range(-2,3)]
            score=min(hypot(x-u,t-y)-.5*(d+w)
                      for i,((u,_),(w,*_)) in enumerate(zip(row,items)) for d,x,t,*_ in items[i+1:])
            score=min(.06,score)-3*max(0,.009-score)
            relays=sum(x*u<0 and min(max(cost(s,(x,t)),cost(s,(u,y))) for s in (-1,1))>.495
                       for (_,x,t,*_),(u,_) in zip(items,row))
            score-=.021*relays+.14*abs(y+.15)+.2*abs(b)
            if score>best:
                goals=row
                best=score
    reach=[(d,x,y) for d,x,y,*_ in items]+[(d,*p) for (d,*_),p in zip(items,goals)]
    def room(p):
        return min(hypot(p[0]-x,p[1]-y)-.5*d for d,x,y in reach)-.46*abs(p[0])-.47*abs(p[1]+.245)
    relay=max(((x,y) for x in (0,-.05,.05) for y in (-.16,-.216,-.28,-.109)),key=room)
    # Check both the approach and the pickup against each occupied slot at
    # the time of a handoff. The wide end of a set can span two neighbors.
    for i,((d,x,y,*_),(u,v)) in enumerate(zip(items,goals)):
        if x*u>=0 or min(max(cost(s,(x,y)),cost(s,(u,v))) for s in (-1,1))<=.495:
            continue
        obstacles=[(b,*p) for (b,*_),p in zip(items[:i],goals)]
        obstacles.extend(j[:3] for j in items[i+1:])
        def gap(p):
            return min(hypot(p[0]-a,p[1]-b)-.5*(r+d) for r,a,b in obstacles)
        if gap(relay)<.024:
            choices=[(a,b) for a in (0,-.05,.05,-.08,.08) for b in (-.16,-.216,-.28,-.109,-.324,-.064)
                     if max(cost(s,(a,b)) for s in (-1,1))<.495]
            relay=max(choices,key=lambda p:min(.046,gap(p))-.20*abs(p[0])-.21*abs(p[1]+.245))
    return goals,relay

def arrange(m,im,number):
    items=sorted(glyphs(im) if number else dolls(im),reverse=number)
    if number:
        goals=pads(im)
    else:
        if len(items)!=5:return
        goals,relay=doll_row(items)
    if len(items)!=len(goals):return
    for (key,x,y,z,a,w),(u,v) in zip(items,goals):
        if hypot(x-u,y-v)<.015: continue
        start=(x,y,z,a)
        # Limit the turn on the way to the pad. A seven is held
        # across its diagonal stroke, not across its top bar.
        face=np.clip(a,-.38,.38) if number and key!=7 and .61<abs(a)<1.18 else a
        stops=[(u,v,z+.008,face)]
        if not number and x*u<0 and min(max(cost(s,start),cost(s,(u,v))) for s in (-1,1))>.495:
            # Put the load down in shared reach before switching hands.
            stops.insert(0,(*relay,z+.005,a))
        for b in stops:
            # A small off-center grip can twist when translating rapidly.
            pace=1.55 if number else 1.37 if key>.078 else 1
            # Keep both fingertips outside the shoulder on descent.
            narrow=not number and z<.84*key and key>.054
            # Clear any taller body the load could cross, including the
            # first neighbor after changing hands.
            lift=.07 if number else .152 if narrow else .102
            # A short piece may also cross a tall neighbor before
            # changing hands. Check the swept footprint of that leg.
            if not number and z<.84*key and not narrow:
                j,k=start[:2]
                dx,dy=b[0]-j,b[1]-k
                for r,u0,v0,*_ in items:
                    t=((u0-j)*dx+(v0-k)*dy)/max(.001,dx*dx+dy*dy)
                    if r>.054 and .05<t<.95 and hypot(u0-j-t*dx,v0-k-t*dy)<.57*(key+r)+.016:
                        lift=.152
            if not m.transfer(start,b,w,lift,pace=pace,margin=.45 if narrow else .24): break
            path=m.park()
            stride=6 if narrow else 26
            for k in range(0,len(path),stride):
                im=yield path[k:k+stride]
            if b!=stops[-1]:
                def score(p):
                    return hypot(p[1]-b[0],p[2]-b[1])+abs(key-p[0])
                landed=min(dolls(im),key=score,default=None)
                if not landed or score(landed)>.067:break
                start=landed[1],landed[2],z,a

def episode(m,text):
    image=yield m.park()
    if text.startswith('stack'):
        yield from stack(m,image,'bowls' in text)
    elif text.startswith('arrange'):
        yield from arrange(m,image,'number' in text)
    else:
        for word,fn in [('fold',fold),('t-shaped',nudge),('pour',pour),('into the box',pack),('broom',sweep),
                        ('mugs',hang),('toaster',toast),('laptop',store_gear)]:
            if word in text:
                g=fn(m,image)
                image=None
                while True:
                    try:path=g.send(image)
                    except StopIteration:break
                    stride=8 if word=='laptop' else 30
                    for k in range(0,len(path),stride):
                        image=yield path[k:k+stride]
                break
    yield m.park(True)

def policy(rgb,instruction,memory):
    if memory is None:
        memory=episode(Motion(),instruction.lower())
        return next(memory),memory
    try:
        return memory.send(rgb),memory
    except StopIteration:
        return [],None
