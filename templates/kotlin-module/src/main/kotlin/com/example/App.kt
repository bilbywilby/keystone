package com.example

fun greeting(name: String): String = "Hello, $name!"

fun main(args: Array<String>) {
    println(greeting(args.firstOrNull() ?: "world"))
}
