using System;
using UnityEngine;

namespace UmmanMekdep.Teacher.Tests.Probes
{
    /// <summary>
    /// Faz 7c: oynatma kipindeki testler için kare sonu kancası. Bütün LateUpdate'lerden (Animator, GazeController,
    /// ArmHelperBones) sonra çalışır; test her karenin son pozunu kare atlamadan ölçer. Yalnızca test derlemesinde
    /// (UNITY_INCLUDE_TESTS) vardır, oyuncu yapısına girmez.
    /// </summary>
    [DefaultExecutionOrder(10000)]
    public sealed class LateFrameHook : MonoBehaviour
    {
        public Action Tick;

        private void LateUpdate()
        {
            Tick?.Invoke();
        }
    }
}
