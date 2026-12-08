"""Guard geometry used by gaze tracking and referee signal verification."""
from pipeline.analyze_people_library import iou
from pipeline.refine_rule_links import pose_supports


def test_normalized_iou_has_no_pixel_area_floor():
    assert abs(iou([.2,.2,.3,.5],[.2,.2,.3,.5])-1)<1e-6
    assert iou([.2,.2,.3,.5],[.6,.2,.7,.5])==0


def signal(keypoints):
    return {'frames':[{'time':1,'referees':[{'track_id':7,'bbox':[.3,.1,.6,.9],'keypoints':keypoints}]}]}, {'frame_time':1,'start_time':1,'track_id':7}


def test_vertical_arm_is_not_direction_signal():
    kp=[[.5,.5,1]for _ in range(17)]
    kp[5]=[.4,.4,1];kp[7]=[.4,.25,1];kp[9]=[.4,.1,1]
    data,episode=signal(kp)
    assert not pose_supports(data,episode,'out_of_bounds')
    assert pose_supports(data,episode,'foul')  # Raised arm necessary, fist still needs visual evidence.


def test_extended_arm_can_support_direction_but_bent_arm_cannot():
    kp=[[.5,.5,1]for _ in range(17)]
    kp[5]=[.4,.4,1];kp[7]=[.55,.4,1];kp[9]=[.7,.4,1]
    data,episode=signal(kp)
    assert pose_supports(data,episode,'out_of_bounds')
    kp[7]=[.55,.65,1]
    assert not pose_supports(data,episode,'out_of_bounds')
