package com.example

import kotlin.test.Test
import kotlin.test.assertEquals

class AppTest {
    @Test
    fun greetsByName() {
        assertEquals("Hello, Keystone!", greeting("Keystone"))
    }
}
