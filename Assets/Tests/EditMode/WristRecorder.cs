using System;
using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7c: oynatma kipinde her karenin son pozunu (Animator, GazeController ve ArmHelperBones'un LateUpdate'inden
    /// sonra) ölçer; test eş yordamı kare atlamadan her kareyi görür.
    /// </summary>
    [DefaultExecutionOrder(10000)]
    internal sealed class WristRecorder : MonoBehaviour
    {
        public WristProbe Probe;
        public int SkinBones = 4;
        public int Frame;
        public Action<int, List<(string side, WristProbe.Sample s)>> OnFrame;

        private void LateUpdate()
        {
            if (Probe == null || OnFrame == null)
            {
                return;
            }
            OnFrame(Frame, Probe.Measure(SkinBones));
            Frame++;
        }
    }
}
